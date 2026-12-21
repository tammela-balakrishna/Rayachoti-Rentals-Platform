"""Operator-only reconciliation of an existing Razorpay order, read-only by default."""
import re

import razorpay
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.payment import Payment, PaymentStatus
from app.services.payment_service import _activate_plan_idempotently, _provider_call

ORDER_ID = re.compile(r"order_[A-Za-z0-9]{1,90}")
PAYMENT_ID = re.compile(r"pay_[A-Za-z0-9]{1,95}")


def _snapshot(payment: Payment) -> tuple:
    return (payment.id, payment.razorpay_order_id, payment.user_id, payment.property_id,
            payment.amount, payment.currency, payment.plan_purchased, payment.plan_duration_days)


def _captured_id(result, order_id: str, amount: int, currency: str) -> tuple[str, str | None]:
    """Fail closed for ambiguous, partial, refunded, malformed or mismatched payments."""
    if not isinstance(result, dict) or not isinstance(result.get("items"), list):
        return "manual_review", None
    items = result["items"]
    if type(result.get("count")) is not int or result["count"] != len(items) or len(items) >= 100:
        return "manual_review", None
    if any(not isinstance(item, dict) or item.get("order_id") != order_id for item in items):
        return "manual_review", None
    captured = [item for item in items if item.get("status") == "captured"]
    if not captured:
        if any(item.get("status") not in {"created", "authorized", "failed"} for item in items):
            return "manual_review", None
        return "not_captured", None
    if len(captured) != 1:
        return "manual_review", None
    entity = captured[0]
    pid = entity.get("id")
    if (not isinstance(pid, str) or not PAYMENT_ID.fullmatch(pid)
        or type(entity.get("amount")) is not int or entity["amount"] != amount
        or entity.get("currency") != currency
        or type(entity.get("amount_refunded")) is not int or entity["amount_refunded"] != 0
        or entity.get("refund_status") is not None):
        return "manual_review", None
    return "eligible", pid


async def reconcile_recorded_order(db: AsyncSession, order_id: str, *, apply: bool = False) -> str:
    """Check one recorded order. Use a dedicated session, never a request transaction."""
    if not ORDER_ID.fullmatch(order_id) or order_id.startswith("order_mock_"):
        return "invalid_order"
    if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
        return "provider_unconfigured"

    query = select(Payment).where(Payment.razorpay_order_id == order_id)
    payment = (await db.execute(query)).scalar_one_or_none()
    if payment is None:
        return "unknown_order"
    if payment.status == PaymentStatus.COMPLETED:
        return "already_completed"
    original = _snapshot(payment)
    amount, currency = payment.amount, payment.currency
    # Do not hold a database lock/transaction while calling an external provider.
    await db.rollback()
    client = razorpay.Client(auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
    result = await _provider_call(client.order.payments, order_id)
    state, payment_id = _captured_id(result, order_id, amount, currency)
    if state != "eligible" or not apply:
        return state

    # Refresh under the same row lock used by the existing webhook/callback path.
    payment = (await db.execute(query.with_for_update().execution_options(populate_existing=True))).scalar_one_or_none()
    if payment is None or _snapshot(payment) != original:
        return "manual_review"
    if payment.status == PaymentStatus.COMPLETED:
        return "already_completed" if payment.razorpay_payment_id == payment_id else "manual_review"
    existing = await db.scalar(select(Payment.id).where(Payment.razorpay_payment_id == payment_id))
    if existing is not None:
        return "manual_review"
    await _activate_plan_idempotently(payment, payment_id, None, db)
    return "reconciled"
