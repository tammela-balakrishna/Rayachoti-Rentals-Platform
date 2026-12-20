"""Property facts with explicit provenance and aggregate search counters."""
from datetime import date, datetime
import uuid
from sqlalchemy import Date, DateTime, ForeignKey, Integer, JSON, String, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import TimestampMixin


class PropertyPassport(TimestampMixin, Base):
    __tablename__ = "property_passports"
    property_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("properties.id", ondelete="RESTRICT"), primary_key=True)
    facts: Mapped[dict] = mapped_column(JSON, default=dict)
    verified_fields: Mapped[list] = mapped_column(JSON, default=list)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    verifier_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"))
    inspection_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("field_verifications.id", ondelete="RESTRICT"))


class SearchTrend(Base):
    __tablename__ = "rental_search_trends"
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    neighborhood_slug: Mapped[str] = mapped_column(String(80), primary_key=True)
    bhk_type: Mapped[str] = mapped_column(String(32), primary_key=True)
    searches: Mapped[int] = mapped_column(Integer, default=0, server_default="0")

class ProviderUsage(Base):
    """Counts successful generated responses and fallback responses, not API billing calls."""
    __tablename__="rental_provider_usage"
    day:Mapped[date]=mapped_column(Date,primary_key=True)
    feature:Mapped[str]=mapped_column(String(32),primary_key=True)
    source:Mapped[str]=mapped_column(String(24),primary_key=True)
    responses:Mapped[int]=mapped_column(Integer,default=0,server_default="0")
