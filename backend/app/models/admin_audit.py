"""Restricted, append-only through the application, staff activity records."""
import uuid
from sqlalchemy import JSON, Index, String, Uuid
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import CreatedAtMixin


class AdminAuditEvent(CreatedAtMixin, Base):
    __tablename__ = "admin_audit_events"
    __table_args__ = (Index("ix_admin_audit_created_id", "created_at", "id"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    # Deliberately no cascading foreign keys: preserve history if accounts disappear.
    actor_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    actor_role: Mapped[str] = mapped_column(String(24), nullable=False)
    target_id: Mapped[uuid.UUID] = mapped_column(Uuid, nullable=False)
    action: Mapped[str] = mapped_column(String(40), nullable=False)
    fields: Mapped[list[str]] = mapped_column(JSON, nullable=False)
