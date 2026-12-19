"""Rental viewing appointments; independent from paid field verifications."""
import uuid
from datetime import datetime

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import TimestampMixin

ACTIVE_BOOKING = "status IN ('pending', 'confirmed')"


class PropertyVisitSlot(TimestampMixin, Base):
    __tablename__ = "property_visit_slots"
    __table_args__ = (
        UniqueConstraint("owner_id", "starts_at", name="uq_visit_owner_time"),
        Index("ix_visit_property_time", "property_id", "starts_at"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"))
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    is_open: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))


class PropertyVisitBooking(TimestampMixin, Base):
    __tablename__ = "property_visit_bookings"
    __table_args__ = (
        CheckConstraint("status IN ('pending','confirmed','rejected','cancelled','completed','no_show')", name="ck_visit_booking_status"),
        Index("uq_visit_active_slot", "slot_id", unique=True,
              postgresql_where=text(ACTIVE_BOOKING), sqlite_where=text(ACTIVE_BOOKING)),
        Index("ix_visit_tenant", "tenant_id"),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    slot_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("property_visit_slots.id", ondelete="RESTRICT"), index=True)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    status: Mapped[str] = mapped_column(String(16), default="pending", server_default="pending")
