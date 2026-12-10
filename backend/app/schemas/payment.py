"""Pydantic schemas for Razorpay plan orders, verification, and ledger."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.payment import PaymentStatus, PlanPurchaseTier


class OwnerPlanResponse(BaseModel):
    """Authoritative owner plan pricing & entitlement descriptor."""

    tier: str
    name_en: str
    name_te: str
    price_paise: int
    price_inr: int
    duration_days: int
    max_photos: int
    video_allowed: bool
    verified_badge: bool
    priority_rank: int
    features: list[str]


class CreateOrderRequest(BaseModel):
    """Request to create a Razorpay order for upgrading a property."""

    property_id: uuid.UUID
    plan_purchased: PlanPurchaseTier


class CreateOrderResponse(BaseModel):
    """Razorpay Checkout initialization payload."""

    payment_id: uuid.UUID
    razorpay_order_id: str
    razorpay_key_id: str | None
    amount_paise: int
    currency: str
    plan_purchased: PlanPurchaseTier
    plan_duration_days: int
    mock_mode: bool = False


class VerifyPaymentRequest(BaseModel):
    """Client-side Razorpay Checkout callback verification payload."""

    razorpay_order_id: str = Field(min_length=5, max_length=100)
    razorpay_payment_id: str = Field(min_length=5, max_length=100)
    razorpay_signature: str = Field(min_length=10, max_length=255)


class PaymentResponse(BaseModel):
    """Serialized payment ledger entry."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    user_id: uuid.UUID
    razorpay_order_id: str
    razorpay_payment_id: str | None
    amount: int
    currency: str
    plan_purchased: PlanPurchaseTier
    plan_duration_days: int
    status: PaymentStatus
    paid_at: datetime | None
    created_at: datetime
