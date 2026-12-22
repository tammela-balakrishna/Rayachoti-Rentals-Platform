"""Anonymous tenant requirements and references to existing owner listings."""
from datetime import date, datetime
import uuid

from sqlalchemy import CheckConstraint, Date, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import CreatedAtMixin


class RentalRequirement(CreatedAtMixin, Base):
    __tablename__ = "rental_requirements"
    __table_args__ = (
        CheckConstraint("max_rent > 0 AND max_rent <= 10000000", name="ck_requirements_budget"),
        Index("ix_requirements_tenant_created", "tenant_id", "created_at"),
        Index("ix_requirements_open", "closed_at", "expires_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    bhk_type: Mapped[str] = mapped_column(String(32), nullable=False)
    neighborhood_slug: Mapped[str | None] = mapped_column(String(80))
    max_rent: Mapped[int] = mapped_column(Integer, nullable=False)
    move_in_date: Mapped[date | None] = mapped_column(Date)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RentalRequirementOffer(CreatedAtMixin, Base):
    __tablename__ = "rental_requirement_offers"
    __table_args__ = (
        UniqueConstraint("requirement_id", "property_id", name="uq_requirement_offer_property"),
        Index("ix_requirement_offers_property", "property_id"),
    )

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    requirement_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("rental_requirements.id", ondelete="RESTRICT"), nullable=False)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False)


    status: Mapped[str] = mapped_column(String(20), default="pending", server_default="pending")
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    response_note: Mapped[str | None] = mapped_column(String(500))
