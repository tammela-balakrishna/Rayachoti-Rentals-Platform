"""Payment routes for Premium Owner Plans and Razorpay Checkout/Webhooks."""

from fastapi import APIRouter, Depends, Header, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.routers.legal import require_current_consent
from app.constants import get_owner_plans
from app.database import get_db
from app.models.payment import Payment
from app.models.user import User, UserRole
from app.schemas.payment import (
    CreateOrderRequest,
    CreateOrderResponse,
    OwnerPlanResponse,
    PaymentResponse,
    VerifyPaymentRequest,
)
from app.services import payment_service
from app.utils.deps import require_roles

router = APIRouter(prefix="/payments", tags=["Payments & Owner Plans"])


@router.get(
    "/plans",
    response_model=list[OwnerPlanResponse],
    summary="Fetch server-authoritative Owner Plans catalog",
)
async def list_owner_plans() -> list[OwnerPlanResponse]:
    return [OwnerPlanResponse(**plan) for plan in get_owner_plans()]


@router.post(
    "/create-order",
    dependencies=[Depends(require_current_consent)],
    response_model=CreateOrderResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Razorpay order for Boost or Assisted Field Plan",
)
async def create_order(
    payload: CreateOrderRequest,
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> CreateOrderResponse:
    return await payment_service.create_razorpay_order(current_user, payload, db)


@router.post(
    "/verify",
    response_model=PaymentResponse,
    summary="Verify Razorpay Checkout signature and activate owner plan",
)
async def verify_payment(
    payload: VerifyPaymentRequest,
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PaymentResponse:
    payment = await payment_service.verify_checkout_payment(current_user, payload, db)
    return PaymentResponse.model_validate(payment)


@router.post(
    "/webhook",
    summary="Handle asynchronous Razorpay webhook notifications idempotently",
)
async def razorpay_webhook(
    request: Request,
    x_razorpay_signature: str | None = Header(default=None, alias="X-Razorpay-Signature"),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    raw_body = await request.body()
    return await payment_service.handle_razorpay_webhook(
        raw_body=raw_body,
        signature=x_razorpay_signature,
        db=db,
    )


@router.get(
    "/me/history",
    response_model=list[PaymentResponse],
    summary="List payment transactions for the authenticated landlord",
)
async def list_my_payments(
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[PaymentResponse]:
    stmt = (
        select(Payment)
        .where(Payment.user_id == current_user.id)
        .order_by(Payment.created_at.desc())
    )
    payments = (await db.execute(stmt)).scalars().all()
    return [PaymentResponse.model_validate(item) for item in payments]
