"""Razorpay payment tracking model for Premium Owner Plans."""

from datetime import datetime
from enum import StrEnum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Integer, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin, pg_enum

if TYPE_CHECKING:
    from app.models.property import Property
    from app.models.user import User


class PlanPurchaseTier(StrEnum):
    """Paid owner upgrade plans."""

    BOOST = "Boost"
    ASSISTED = "Assisted"


class PaymentStatus(StrEnum):
    """Razorpay order payment lifecycle states."""

    PENDING = "Pending"
    COMPLETED = "Completed"
    FAILED = "Failed"


class Payment(TimestampMixin, Base):
    """Razorpay transaction ledger linked to property plan upgrades."""

    __tablename__ = "payments"
    __table_args__ = (
        CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
        CheckConstraint("plan_duration_days > 0", name="ck_payments_duration_positive"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    property_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("properties.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    razorpay_order_id: Mapped[str] = mapped_column(
        String(100),
        unique=True,
        index=True,
        nullable=False,
    )
    razorpay_payment_id: Mapped[str | None] = mapped_column(
        String(100),
        unique=True,
        nullable=True,
    )
    razorpay_signature: Mapped[str | None] = mapped_column(String(255), nullable=True)
    amount: Mapped[int] = mapped_column(Integer, nullable=False)  # Stored in paise
    currency: Mapped[str] = mapped_column(String(10), default="INR", server_default="INR", nullable=False)
    plan_purchased: Mapped[PlanPurchaseTier] = mapped_column(
        pg_enum(PlanPurchaseTier, "plan_purchase_tier_enum"),
        nullable=False,
    )
    plan_duration_days: Mapped[int] = mapped_column(Integer, nullable=False)
    status: Mapped[PaymentStatus] = mapped_column(
        pg_enum(PaymentStatus, "payment_status_enum"),
        default=PaymentStatus.PENDING,
        server_default=PaymentStatus.PENDING.value,
        nullable=False,
    )
    failure_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    paid_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    property: Mapped["Property"] = relationship(back_populates="payments")
    user: Mapped["User"] = relationship(back_populates="payments")
