"""Private alerts and optional browser push registrations."""
from datetime import datetime
import uuid
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, String, UniqueConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import CreatedAtMixin


class ListingAlert(Base):
    __tablename__ = "listing_alerts"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    neighborhood_slug: Mapped[str | None] = mapped_column(String(80))
    bhk_type: Mapped[str | None] = mapped_column(String(32))
    max_rent: Mapped[int | None] = mapped_column(Integer)


class Notification(CreatedAtMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (UniqueConstraint("user_id", "event_key", name="uq_notification_event"),
                      Index("ix_notification_user_created", "user_id", "created_at"),
                      Index("ix_notification_push", "push_done", "created_at"))
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    event_key: Mapped[str] = mapped_column(String(160))
    kind: Mapped[str] = mapped_column(String(40))
    path: Mapped[str] = mapped_column(String(260))
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    push_done: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    push_attempts: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class PushDevice(CreatedAtMixin, Base):
    __tablename__ = "push_devices"
    token: Mapped[str] = mapped_column(String(512), primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
