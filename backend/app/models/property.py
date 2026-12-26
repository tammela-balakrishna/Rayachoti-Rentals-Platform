"""Property model for hyper-local Rayachoti listings and owner plans."""

from datetime import date, datetime
from enum import StrEnum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    Uuid,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin, pg_enum

if TYPE_CHECKING:
    from app.models.field_visit import FieldVerification
    from app.models.inquiry import PropertyInquiry
    from app.models.payment import Payment
    from app.models.user import User


class BHKType(StrEnum):
    """Supported residential and commercial configuration types."""

    ONE_BHK = "1BHK"
    TWO_BHK = "2BHK"
    THREE_BHK = "3BHK"
    FOUR_BHK_PLUS = "4BHK+"
    SINGLE_ROOM = "Single Room"
    STUDIO = "Studio / 1RK"
    PG_HOSTEL = "PG / Hostel"
    SHOP = "Shop"
    OFFICE = "Office"
    GODOWN = "Godown"
    COMMERCIAL = "Commercial"


class TargetTenant(StrEnum):
    """Preferred tenant profile specified by landlord."""

    FAMILY = "Family"
    BACHELORS = "Bachelors"
    STUDENTS = "Students"
    ANY = "Any"


class FurnishingType(StrEnum):
    """Furnishing state of the rental property."""

    UNFURNISHED = "Unfurnished"
    SEMI_FURNISHED = "Semi-Furnished"
    FULLY_FURNISHED = "Fully Furnished"


class PlanTier(StrEnum):
    """Owner monetization tier controlling ranking and verification status."""

    FREE = "Free"
    BOOST = "Boost"
    ASSISTED = "Assisted"


JSONBCompatible = JSON().with_variant(JSONB(), "postgresql")


class Property(TimestampMixin, Base):
    """Rental property listing in Rayachoti, Annamayya District."""

    __tablename__ = "properties"
    __table_args__ = (
        Index(
            "ix_properties_search_priority",
            "is_active",
            "plan_tier",
            "neighborhood",
            "bhk_type",
            "rent_amount",
        ),
        Index("ix_properties_neighborhood_lower", text("lower(neighborhood)")),
        Index("ix_properties_owner_active", "owner_id", "is_active"),
        Index("ix_properties_availability_radar", "availability_upcoming", "is_active", "availability_expires_at", "available_from"),
        CheckConstraint("rent_amount > 0", name="ck_properties_rent_positive"),
        CheckConstraint("security_deposit >= 0", name="ck_properties_deposit_non_negative"),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    owner_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    slug: Mapped[str] = mapped_column(String(220), unique=True, index=True, nullable=False)
    title: Mapped[str] = mapped_column(String(180), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    rent_amount: Mapped[int] = mapped_column(Integer, nullable=False)
    security_deposit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    bhk_type: Mapped[BHKType] = mapped_column(
        pg_enum(BHKType, "bhk_type_enum"),
        nullable=False,
    )
    target_tenant: Mapped[TargetTenant | None] = mapped_column(
        pg_enum(TargetTenant, "target_tenant_enum"),
        default=TargetTenant.ANY,
        server_default=TargetTenant.ANY.value,
        nullable=True,
    )
    furnishing: Mapped[FurnishingType | None] = mapped_column(
        pg_enum(FurnishingType, "furnishing_enum"),
        default=FurnishingType.UNFURNISHED,
        server_default=FurnishingType.UNFURNISHED.value,
        nullable=True,
    )
    neighborhood: Mapped[str] = mapped_column(String(100), index=True, nullable=False)
    landmark: Mapped[str | None] = mapped_column(String(160), nullable=True)
    full_address: Mapped[str | None] = mapped_column(Text, nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    images: Mapped[list[str]] = mapped_column(
        JSONBCompatible,
        default=list,
        nullable=False,
    )
    video_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    amenities: Mapped[dict[str, bool]] = mapped_column(
        JSONBCompatible,
        default=dict,
        nullable=False,
    )
    is_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    plan_tier: Mapped[PlanTier] = mapped_column(
        pg_enum(PlanTier, "plan_tier_enum"),
        default=PlanTier.FREE,
        server_default=PlanTier.FREE.value,
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        server_default=text("true"),
        nullable=False,
    )
    plan_expires_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    rental_status: Mapped[str] = mapped_column(
        String(24), CheckConstraint("rental_status IN ('available','rented','temporarily_unavailable')", name="ck_properties_rental_status"),
        default="available", server_default="available", nullable=False,
    )
    available_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    availability_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    availability_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    availability_upcoming: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    availability_cycle: Mapped[int] = mapped_column(Integer, default=1, server_default=text("1"), nullable=False)

    @property
    def availability_state(self) -> str:
        from app.services.property_service import availability_state
        return availability_state(self)

    view_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        server_default=text("0"),
        nullable=False,
    )

    owner: Mapped["User"] = relationship(back_populates="properties")
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
    )
    inquiries: Mapped[list["PropertyInquiry"]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
    )
    field_verifications: Mapped[list["FieldVerification"]] = relationship(
        back_populates="property",
        cascade="all, delete-orphan",
    )

