"""Assisted Field Plan on-site verification workflow model."""

from datetime import datetime
from enum import StrEnum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import TimestampMixin, pg_enum

if TYPE_CHECKING:
    from app.models.property import Property
    from app.models.user import User


class FieldVerificationStatus(StrEnum):
    """Workflow stages for Bala Tech field verification visits."""

    REQUESTED = "Requested"
    ASSIGNED = "Assigned"
    VISITED = "Visited"
    VERIFIED = "Verified"
    REJECTED = "Rejected"


class FieldVerification(TimestampMixin, Base):
    """Tracks field executive visits for Assisted Field Plan listings."""

    __tablename__ = "field_verifications"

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
    requested_by_id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
    )
    assigned_agent_id: Mapped[uuid.UUID | None] = mapped_column(
        Uuid(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    status: Mapped[FieldVerificationStatus] = mapped_column(
        pg_enum(FieldVerificationStatus, "field_verification_status_enum"),
        default=FieldVerificationStatus.REQUESTED,
        server_default=FieldVerificationStatus.REQUESTED.value,
        nullable=False,
    )
    visit_notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    scheduled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    property: Mapped["Property"] = relationship(back_populates="field_verifications")
    requested_by: Mapped["User"] = relationship(
        back_populates="requested_verifications",
        foreign_keys=[requested_by_id],
    )
    assigned_agent: Mapped["User | None"] = relationship(
        back_populates="assigned_verifications",
        foreign_keys=[assigned_agent_id],
    )
