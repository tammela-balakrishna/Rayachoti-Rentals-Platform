"""One private, bounded status record per scheduled job."""
from datetime import datetime
from sqlalchemy import CheckConstraint, DateTime, Integer, String
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base


class ScheduledJobHealth(Base):
    __tablename__ = "scheduled_job_health"
    __table_args__ = (
        CheckConstraint("job IN ('reminders','digests','push')", name="ck_scheduled_job_name"),
        CheckConstraint("status IN ('success','failed','disabled')", name="ck_scheduled_job_status"),
        CheckConstraint("duration_ms >= 0", name="ck_scheduled_job_duration"),
    )
    job: Mapped[str] = mapped_column(String(24), primary_key=True)
    status: Mapped[str] = mapped_column(String(16), nullable=False)
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_success_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    duration_ms: Mapped[int] = mapped_column(Integer, nullable=False)
