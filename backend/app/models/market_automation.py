"""Opt-in digest scheduling, private issues and per-availability-cycle deduplication."""
from datetime import datetime
import uuid
from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Integer, JSON, String
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import CreatedAtMixin

class DigestPreference(Base):
    __tablename__="rental_digest_preferences"
    __table_args__=(Index("ix_digest_due","enabled","next_run_at"),)
    user_id:Mapped[uuid.UUID]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"),primary_key=True)
    enabled:Mapped[bool]=mapped_column(Boolean,default=False,server_default="false")
    cadence:Mapped[str]=mapped_column(String(8),default="daily",server_default="daily")
    neighborhood_slug:Mapped[str|None]=mapped_column(String(80))
    bhk_type:Mapped[str|None]=mapped_column(String(32))
    max_rent:Mapped[int|None]=mapped_column(Integer)
    amenities:Mapped[list[str]]=mapped_column(JSON,default=list)
    quiet_start:Mapped[int]=mapped_column(Integer,default=22)
    quiet_end:Mapped[int]=mapped_column(Integer,default=8)
    next_run_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))
    last_run_at:Mapped[datetime|None]=mapped_column(DateTime(timezone=True))

class DigestIssue(CreatedAtMixin,Base):
    __tablename__="rental_digest_issues"
    __table_args__=(Index("ix_digest_user_created","user_id","created_at"),)
    id:Mapped[uuid.UUID]=mapped_column(primary_key=True,default=uuid.uuid4)
    user_id:Mapped[uuid.UUID]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"))
    property_ids:Mapped[list[str]]=mapped_column(JSON)

class DigestSeen(Base):
    __tablename__="rental_digest_seen"
    user_id:Mapped[uuid.UUID]=mapped_column(ForeignKey("users.id",ondelete="RESTRICT"),primary_key=True)
    property_id:Mapped[uuid.UUID]=mapped_column(ForeignKey("properties.id",ondelete="RESTRICT"),primary_key=True)
    cycle:Mapped[int]=mapped_column(Integer,primary_key=True)
