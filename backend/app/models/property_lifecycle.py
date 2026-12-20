"""Private append-only listing lifecycle snapshots and tenant vacancy subscriptions."""
from datetime import date, datetime
import uuid
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Index, Integer, String, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import CreatedAtMixin


class PropertyLifecycleEvent(CreatedAtMixin, Base):
    __tablename__ = "property_lifecycle_events"
    __table_args__ = (Index("ix_lifecycle_property_created", "property_id", "created_at"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"))
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    event_type: Mapped[str] = mapped_column(String(40))
    rental_status: Mapped[str] = mapped_column(String(24))
    upcoming: Mapped[bool] = mapped_column(Boolean)
    active: Mapped[bool] = mapped_column(Boolean)
    rent_amount: Mapped[int] = mapped_column(Integer)
    available_from: Mapped[date | None] = mapped_column(Date)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verified: Mapped[bool] = mapped_column(Boolean)
    market_observed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text('false'))
    market_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class PropertyInterest(CreatedAtMixin, Base):
    __tablename__ = "property_interests"
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), primary_key=True, index=True)
