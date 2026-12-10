"""Tenant inquiry and owner-contact reveal lead log model."""

from enum import StrEnum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import CreatedAtMixin, pg_enum

if TYPE_CHECKING:
    from app.models.property import Property
    from app.models.user import User


class InquiryType(StrEnum):
    """Type of tenant-to-landlord contact interaction."""

    PHONE_REVEAL = "phone_reveal"
    WHATSAPP = "whatsapp"
    CALLBACK = "callback"


class PropertyInquiry(CreatedAtMixin, Base):
    """Logs authenticated tenant contact reveals and callback requests."""

    __tablename__ = "property_inquiries"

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
    tenant_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    inquiry_type: Mapped[InquiryType] = mapped_column(
        pg_enum(InquiryType, "inquiry_type_enum"),
        default=InquiryType.PHONE_REVEAL,
        server_default=InquiryType.PHONE_REVEAL.value,
        nullable=False,
    )
    message: Mapped[str | None] = mapped_column(Text, nullable=True)

    property: Mapped["Property"] = relationship(back_populates="inquiries")
    tenant: Mapped["User"] = relationship(back_populates="inquiries")
