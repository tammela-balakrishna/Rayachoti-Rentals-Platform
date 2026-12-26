"""Admin-curated external rental references; deliberately not bookable properties."""
import uuid
from sqlalchemy import Boolean, CheckConstraint, ForeignKey, Integer, String, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import TimestampMixin


class ExternalListing(TimestampMixin, Base):
    __tablename__ = "external_listings"
    __table_args__ = (
        CheckConstraint("monthly_rent_inr > 0", name="ck_external_rent_positive"),
        CheckConstraint("area_sqft IS NULL OR area_sqft > 0", name="ck_external_area_positive"),
        CheckConstraint("deposit_inr IS NULL OR deposit_inr >= 0", name="ck_external_deposit_nonnegative"),
        CheckConstraint("NOT published OR (rights_confirmed AND source_url IS NOT NULL)", name="ck_external_publish_rights"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    manager_id: Mapped[uuid.UUID] = mapped_column(Uuid, ForeignKey("users.id", ondelete="RESTRICT"), nullable=False)
    source_key: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    source_platform: Mapped[str] = mapped_column(String(80), nullable=False)
    source_url: Mapped[str | None] = mapped_column(String(1000))
    locality: Mapped[str] = mapped_column(String(100), nullable=False)
    configuration: Mapped[str] = mapped_column(String(40), nullable=False)
    property_type: Mapped[str | None] = mapped_column(String(40))
    furnishing: Mapped[str | None] = mapped_column(String(40))
    bathrooms: Mapped[int | None] = mapped_column(Integer)
    area_sqft: Mapped[int | None] = mapped_column(Integer)
    monthly_rent_inr: Mapped[int] = mapped_column(Integer, nullable=False)
    deposit_inr: Mapped[int | None] = mapped_column(Integer)
    deposit_approximate: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    representative_image_url: Mapped[str | None] = mapped_column(String(1000))
    rights_confirmed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"))
    published: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False, server_default=text("false"), index=True)
