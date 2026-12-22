"""Phase 2 private rental operations."""
import uuid
from datetime import date, datetime
from sqlalchemy import Boolean, Uuid, String, Text, Integer, Date, DateTime, JSON, ForeignKey, UniqueConstraint, CheckConstraint, Index, text
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base
from app.models.base import utc_now

class RentalLead(Base):
    __tablename__ = "rental_leads"
    __table_args__ = (UniqueConstraint("property_id", "tenant_id", name="uq_rental_lead_pair"), CheckConstraint("status IN ('new','contacted','visit_scheduled','negotiation','converted','closed')", name="ck_lead_status"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), index=True, nullable=False)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    follow_up_notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    next_follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class LeadEvent(Base):
    __tablename__ = "rental_lead_events"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    lead_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("rental_leads.id", ondelete="RESTRICT"), index=True, nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class Conversation(Base):
    __tablename__ = "rental_conversations"
    __table_args__ = (UniqueConstraint("property_id", "tenant_id", "owner_id", name="uq_conversation_pair"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), index=True, nullable=False)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    blocked_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class Message(Base):
    __tablename__ = "rental_messages"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    conversation_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("rental_conversations.id", ondelete="RESTRICT"), index=True, nullable=False)
    sender_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    content: Mapped[str] = mapped_column(Text(), nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class PropertyReport(Base):
    __tablename__ = "property_reports"
    __table_args__ = (UniqueConstraint("property_id", "reporter_id", name="uq_property_report_pair"), CheckConstraint("status IN ('submitted','reviewing','resolved','dismissed')", name="ck_property_report_status"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), index=True, nullable=False)
    reporter_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    reason: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    resolution: Mapped[str | None] = mapped_column(Text(), nullable=True)
    reviewed_by: Mapped[uuid.UUID | None] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class Tenancy(Base):
    __tablename__ = "tenancies"
    __table_args__ = (CheckConstraint("monthly_rent_paise > 0 AND deposit_paise >= 0 AND due_day BETWEEN 1 AND 28", name="ck_tenancy_amounts"), CheckConstraint("status IN ('pending','active','declined','withdrawn','ended')", name="ck_tenancy_status"), CheckConstraint("end_date IS NULL OR end_date >= start_date", name="ck_tenancy_dates"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), index=True, nullable=False)
    tenant_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    monthly_rent_paise: Mapped[int] = mapped_column(Integer(), nullable=False)
    deposit_paise: Mapped[int] = mapped_column(Integer(), nullable=False)
    start_date: Mapped[date] = mapped_column(Date(), nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date(), nullable=True)
    due_day: Mapped[int] = mapped_column(Integer(), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    end_requested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    auto_invoice_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"), nullable=False)
    agreement_snapshot: Mapped[dict | None] = mapped_column(JSON(), nullable=True)
    tenant_confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    terms: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class RentInvoice(Base):
    __tablename__ = "rent_invoices"
    __table_args__ = (UniqueConstraint("tenancy_id", "billing_month", name="uq_invoice_month"), CheckConstraint("amount_paise > 0", name="ck_rent_invoice_amount"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    tenancy_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("tenancies.id", ondelete="RESTRICT"), index=True, nullable=False)
    reminder_sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    billing_month: Mapped[date] = mapped_column(Date(), nullable=False)
    due_date: Mapped[date] = mapped_column(Date(), nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class RentPayment(Base):
    __tablename__ = "rent_payment_records"
    __table_args__ = (CheckConstraint("amount_paise > 0 AND status IN ('pending','confirmed','declined')", name="ck_rent_payment"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    invoice_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("rent_invoices.id", ondelete="RESTRICT"), index=True, nullable=False)
    recorded_by: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    amount_paise: Mapped[int] = mapped_column(Integer(), nullable=False)
    method: Mapped[str] = mapped_column(String(20), nullable=False)
    reference: Mapped[str | None] = mapped_column(String(120), nullable=True)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    paid_at: Mapped[date] = mapped_column(Date(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class Maintenance(Base):
    __tablename__ = "maintenance_requests"
    __table_args__ = (CheckConstraint("status IN ('open','acknowledged','in_progress','resolved')", name="ck_maintenance_status"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    tenancy_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("tenancies.id", ondelete="RESTRICT"), index=True, nullable=False)
    reported_by: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    description: Mapped[str] = mapped_column(Text(), nullable=False)
    priority: Mapped[str] = mapped_column(String(20), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class MaintenanceEvent(Base):
    __tablename__ = "maintenance_events"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    request_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("maintenance_requests.id", ondelete="RESTRICT"), index=True, nullable=False)
    actor_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    event_type: Mapped[str] = mapped_column(String(30), nullable=False)
    note: Mapped[str | None] = mapped_column(Text(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class OwnerDraft(Base):
    __tablename__ = "owner_listing_drafts"
    __table_args__ = (UniqueConstraint("owner_id", name="uq_owner_listing_draft"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    data: Mapped[dict] = mapped_column(JSON(), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class Building(Base):
    __tablename__ = "rental_buildings"
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    neighborhood: Mapped[str] = mapped_column(String(100), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class BuildingUnit(Base):
    __tablename__ = "rental_building_units"
    __table_args__ = (UniqueConstraint("property_id", name="uq_building_property"), UniqueConstraint("building_id", "unit_label", name="uq_building_unit_label"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    building_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("rental_buildings.id", ondelete="RESTRICT"), index=True, nullable=False)
    property_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), index=True, nullable=False)
    unit_label: Mapped[str] = mapped_column(String(60), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

class RentalReview(Base):
    __tablename__ = "rental_reviews"
    __table_args__ = (UniqueConstraint("tenancy_id", "author_id", name="uq_tenancy_review"), CheckConstraint("rating BETWEEN 1 AND 5 AND status IN ('pending','published','rejected')", name="ck_rental_review"),)
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4, nullable=False)
    tenancy_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("tenancies.id", ondelete="RESTRICT"), index=True, nullable=False)
    author_id: Mapped[uuid.UUID] = mapped_column(Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), index=True, nullable=False)
    rating: Mapped[int] = mapped_column(Integer(), nullable=False)
    comment: Mapped[str] = mapped_column(Text(), nullable=False)
    status: Mapped[str] = mapped_column(String(20), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, onupdate=utc_now, nullable=False)

Index("uq_active_tenancy_property", Tenancy.property_id, unique=True, postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'"))


class MaintenanceAttachment(Base):
    __tablename__ = "maintenance_attachments"
    __table_args__ = (
        UniqueConstraint("public_id", name="uq_maintenance_attachment_public_id"),
        CheckConstraint("status IN ('pending','ready')", name="ck_maintenance_attachment_status"),
        CheckConstraint("size_bytes IS NULL OR (size_bytes > 0 AND size_bytes <= 5242880)", name="ck_maintenance_attachment_size"),
    )
    id: Mapped[uuid.UUID] = mapped_column(Uuid(), primary_key=True, default=uuid.uuid4)
    request_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("maintenance_requests.id", ondelete="RESTRICT"), index=True)
    uploader_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="RESTRICT"), index=True)
    public_id: Mapped[str] = mapped_column(String(255), nullable=False)
    status: Mapped[str] = mapped_column(String(16), default="pending", nullable=False)
    format: Mapped[str | None] = mapped_column(String(12), nullable=True)
    size_bytes: Mapped[int | None] = mapped_column(Integer(), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now, nullable=False)
