"""Razorpay order creation, HMAC verification, and idempotent plan activation."""

import asyncio
from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import json
import uuid

from fastapi import HTTPException, status
import razorpay
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.field_visit import FieldVerification, FieldVerificationStatus
from app.models.payment import Payment, PaymentStatus, PlanPurchaseTier
from app.models.property import PlanTier, Property
from app.models.user import User, UserRole
from app.schemas.payment import (
    CreateOrderRequest,
    CreateOrderResponse,
    VerifyPaymentRequest,
)


def resolve_plan_pricing(plan: PlanPurchaseTier) -> tuple[int, int]:
    """Return authoritative (amount_paise, duration_days) from server settings."""
    if plan == PlanPurchaseTier.BOOST:
        return settings.BOOST_PLAN_PRICE_PAISE, settings.BOOST_PLAN_DURATION_DAYS
    if plan == PlanPurchaseTier.ASSISTED:
        return settings.ASSISTED_PLAN_PRICE_PAISE, settings.ASSISTED_PLAN_DURATION_DAYS
    raise HTTPException(status_code=400, detail="Unsupported paid plan tier.")


def _razorpay_configured() -> bool:
    return bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET)


async def create_razorpay_order(
    owner: User, payload: CreateOrderRequest, db: AsyncSession
) -> CreateOrderResponse:
    """Create a Razorpay order for upgrading an owned property."""
    prop = (
        await db.execute(select(Property).where(Property.id == payload.property_id))
    ).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="Property not found.")
    if prop.owner_id != owner.id and owner.role != UserRole.ADMIN:
        raise HTTPException(
            status_code=403, detail="You can only upgrade your own property listings."
        )

    amount_paise, duration_days = resolve_plan_pricing(payload.plan_purchased)
    receipt = f"rc_{str(prop.id).replace('-', '')[:12]}_{uuid.uuid4().hex[:8]}"

    mock_mode = False
    if _razorpay_configured():
        client = razorpay.Client(
            auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET)
        )
        rp_order = await asyncio.to_thread(
            client.order.create,
            {
                "amount": amount_paise,
                "currency": "INR",
                "receipt": receipt,
                "notes": {
                    "property_id": str(prop.id),
                    "user_id": str(owner.id),
                    "plan": payload.plan_purchased.value,
                },
            },
        )
        razorpay_order_id = rp_order["id"]
    elif settings.ALLOW_MOCK_PAYMENTS:
        mock_mode = True
        razorpay_order_id = f"order_mock_{uuid.uuid4().hex[:14]}"
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Razorpay credentials are not configured on the server.",
        )

    payment = Payment(
        property_id=prop.id,
        user_id=owner.id,
        razorpay_order_id=razorpay_order_id,
        amount=amount_paise,
        currency="INR",
        plan_purchased=payload.plan_purchased,
        plan_duration_days=duration_days,
        status=PaymentStatus.PENDING,
    )
    db.add(payment)
    await db.commit()
    await db.refresh(payment)

    return CreateOrderResponse(
        payment_id=payment.id,
        razorpay_order_id=razorpay_order_id,
        razorpay_key_id=settings.RAZORPAY_KEY_ID,
        amount_paise=amount_paise,
        currency="INR",
        plan_purchased=payload.plan_purchased,
        plan_duration_days=duration_days,
        mock_mode=mock_mode,
    )


async def _activate_plan_idempotently(
    payment: Payment,
    razorpay_payment_id: str,
    signature: str | None,
    db: AsyncSession,
) -> Payment:
    """Activate property plan & Assisted field verification request exactly once."""
    if payment.status == PaymentStatus.COMPLETED:
        return payment

    now = datetime.now(timezone.utc)
    payment.razorpay_payment_id = razorpay_payment_id
    if signature:
        payment.razorpay_signature = signature
    payment.status = PaymentStatus.COMPLETED
    payment.paid_at = now

    prop = (
        await db.execute(select(Property).where(Property.id == payment.property_id))
    ).scalar_one()

    from app.services.property_service import aware
    previous_expiry = aware(prop.plan_expires_at)
    base_time = previous_expiry if previous_expiry and previous_expiry > now and prop.plan_tier != PlanTier.FREE else now
    prop.plan_tier = PlanTier(payment.plan_purchased.value)
    prop.plan_expires_at = base_time + timedelta(days=payment.plan_duration_days)
    # Payment extends advertising, not owner confirmation or manual publication.
    from app.services.property_lifecycle import record_lifecycle
    from app.models.user import User
    record_lifecycle(db,prop,None,"plan_updated",bool(await db.scalar(select(User.is_active).where(User.id==prop.owner_id))))

    if payment.plan_purchased == PlanPurchaseTier.ASSISTED:
        open_verification = (
            await db.execute(
                select(FieldVerification).where(
                    FieldVerification.property_id == prop.id,
                    FieldVerification.status.in_(
                        [
                            FieldVerificationStatus.REQUESTED,
                            FieldVerificationStatus.ASSIGNED,
                            FieldVerificationStatus.VISITED,
                        ]
                    ),
                )
            )
        ).scalar_one_or_none()
        if open_verification is None:
            db.add(
                FieldVerification(
                    property_id=prop.id,
                    requested_by_id=payment.user_id,
                    status=FieldVerificationStatus.REQUESTED,
                )
            )

    await db.commit()
    await db.refresh(payment)
    return payment


def _verify_hmac_sha256(message: bytes, secret: str, signature: str) -> bool:
    expected = hmac.new(secret.encode("utf-8"), message, hashlib.sha256).hexdigest()
    return hmac.compare_digest(expected, signature)


async def verify_checkout_payment(
    owner: User, payload: VerifyPaymentRequest, db: AsyncSession
) -> Payment:
    """Verify Razorpay Checkout callback signature and activate the upgraded plan."""
    stmt = (
        select(Payment)
        .where(Payment.razorpay_order_id == payload.razorpay_order_id)
        .with_for_update()
    )
    payment = (await db.execute(stmt)).scalar_one_or_none()
    if payment is None:
        raise HTTPException(status_code=404, detail="Payment order not found.")
    if payment.user_id != owner.id and owner.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized for this payment.")

    is_mock_order = payment.razorpay_order_id.startswith("order_mock_")
    if is_mock_order and settings.ALLOW_MOCK_PAYMENTS:
        pass
    elif _razorpay_configured():
        signed_payload = f"{payload.razorpay_order_id}|{payload.razorpay_payment_id}".encode(
            "utf-8"
        )
        if not _verify_hmac_sha256(
            signed_payload, settings.RAZORPAY_KEY_SECRET or "", payload.razorpay_signature
        ):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Payment signature verification failed.",
            )
        client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        entity = await asyncio.to_thread(client.payment.fetch, payload.razorpay_payment_id)
        if (entity.get("order_id") != payment.razorpay_order_id
            or entity.get("amount") != payment.amount
            or entity.get("currency") != payment.currency
            or entity.get("status") != "captured"):
            raise HTTPException(status_code=400, detail="Payment is not captured or does not match the order.")
    else:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Razorpay verification is not configured.",
        )

    return await _activate_plan_idempotently(
        payment=payment,
        razorpay_payment_id=payload.razorpay_payment_id,
        signature=payload.razorpay_signature,
        db=db,
    )


async def handle_razorpay_webhook(
    raw_body: bytes, signature: str | None, db: AsyncSession
) -> dict[str, str]:
    """Verify Razorpay webhook signature on raw bytes and process payment events."""
    if not settings.RAZORPAY_WEBHOOK_SECRET:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Razorpay webhook secret is not configured.",
        )
    if not signature or not _verify_hmac_sha256(
        raw_body, settings.RAZORPAY_WEBHOOK_SECRET, signature
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid Razorpay webhook signature.",
        )

    event_payload = json.loads(raw_body.decode("utf-8"))
    event_name = event_payload.get("event", "")
    payment_entity = (
        event_payload.get("payload", {}).get("payment", {}).get("entity", {})
    )
    order_id = payment_entity.get("order_id")
    payment_id = payment_entity.get("id")

    if not order_id:
        return {"status": "ignored", "reason": "missing_order_id"}

    stmt = (
        select(Payment)
        .where(Payment.razorpay_order_id == order_id)
        .with_for_update()
    )
    payment = (await db.execute(stmt)).scalar_one_or_none()
    if payment is None:
        return {"status": "ignored", "reason": "unknown_order_id"}

    if event_name == "payment.captured" and payment_id:
        if not (settings.ALLOW_MOCK_PAYMENTS and order_id.startswith("order_mock_")):
            if (payment_entity.get("amount") != payment.amount
                or payment_entity.get("currency") != payment.currency
                or payment_entity.get("status") != "captured"):
                raise HTTPException(status_code=400, detail="Captured payment does not match order.")
        await _activate_plan_idempotently(
            payment=payment,
            razorpay_payment_id=payment_id,
            signature=None,
            db=db,
        )
        return {"status": "processed", "event": event_name}

    if event_name == "payment.failed" and payment.status == PaymentStatus.PENDING:
        payment.status = PaymentStatus.FAILED
        payment.failure_reason = payment_entity.get("error_description") or "Payment failed"
        await db.commit()
        return {"status": "processed", "event": event_name}

    return {"status": "ignored", "event": event_name}
