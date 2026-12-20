"""Private owner acquisition records and anonymous QR counters."""
from datetime import date, datetime
import uuid
from sqlalchemy import Date, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint, CheckConstraint, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import CreatedAtMixin, TimestampMixin


class PropertyQRDay(Base):
    __tablename__ = "property_qr_days"
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    scans: Mapped[int] = mapped_column(Integer, default=0, server_default="0")


class VacancyReport(TimestampMixin, Base):
    __tablename__ = "vacancy_reports"
    __table_args__ = (
        CheckConstraint("status IN ('submitted','under_review','owner_contacted','approved','rejected','listed')", name="ck_vacancy_report_status"),
        Index("ix_vacancy_report_queue", "status", "assigned_agent_id"),
        Index("ix_vacancy_report_reporter", "reporter_id", "created_at"),
        Index("ix_vacancy_report_fingerprint", "fingerprint", "created_at"),
        Index("uq_vacancy_open_fingerprint", "fingerprint", unique=True, postgresql_where=text("status IN ('submitted','under_review','owner_contacted','approved')"), sqlite_where=text("status IN ('submitted','under_review','owner_contacted','approved')")),
    )
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    reporter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    assigned_agent_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    owner_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    property_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), unique=True)
    neighborhood_slug: Mapped[str] = mapped_column(String(80))
    landmark: Mapped[str] = mapped_column(String(160))
    bhk_type: Mapped[str] = mapped_column(String(32))
    fingerprint: Mapped[str] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(24), default="submitted", server_default="submitted")
    # Re-encoded, bounded thumbnail. Never returned by list/public responses.
    photo: Mapped[str | None] = mapped_column(Text, deferred=True)
    owner_consented_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    review_note: Mapped[str | None] = mapped_column(String(500))


class VacancyAudit(CreatedAtMixin, Base):
    __tablename__ = "vacancy_report_audit"
    __table_args__ = (Index("ix_vacancy_audit_report", "report_id", "created_at"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vacancy_reports.id", ondelete="RESTRICT"))
    actor_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    action: Mapped[str] = mapped_column(String(40))


class VacancyAbuse(CreatedAtMixin, Base):
    __tablename__ = "vacancy_report_abuse"
    __table_args__ = (UniqueConstraint("report_id", "reporter_id", name="uq_vacancy_abuse_user"),)
    id: Mapped[uuid.UUID] = mapped_column(primary_key=True, default=uuid.uuid4)
    report_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("vacancy_reports.id", ondelete="RESTRICT"))
    reporter_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    reason: Mapped[str] = mapped_column(String(300))
