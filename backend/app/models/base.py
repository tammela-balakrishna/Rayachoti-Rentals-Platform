"""Shared ORM model mixins and SQLAlchemy enum helper."""

from datetime import datetime, timezone
from enum import StrEnum

from sqlalchemy import DateTime, Enum as SAEnum, func
from sqlalchemy.orm import Mapped, mapped_column


def utc_now() -> datetime:
    """Return timezone-aware current UTC datetime."""
    return datetime.now(timezone.utc)


def pg_enum(enum_cls: type[StrEnum], name: str) -> SAEnum:
    """Create a SQLAlchemy Enum persisting StrEnum values cleanly."""
    return SAEnum(
        enum_cls,
        name=name,
        values_callable=lambda obj: [item.value for item in obj],
    )


class CreatedAtMixin:
    """Adds timezone-aware created_at timestamp column."""

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        server_default=func.now(),
        nullable=False,
    )


class TimestampMixin(CreatedAtMixin):
    """Adds timezone-aware created_at and updated_at columns."""

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        onupdate=utc_now,
        server_default=func.now(),
        nullable=False,
    )
