"""Private tenant shortlist. Only identifiers are persisted, not property snapshots."""
import uuid

from sqlalchemy import ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base
from app.models.base import CreatedAtMixin


class SavedProperty(CreatedAtMixin, Base):
    __tablename__ = "saved_properties"
    __table_args__ = (Index("ix_saved_properties_property", "property_id"),)

    tenant_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), primary_key=True)
