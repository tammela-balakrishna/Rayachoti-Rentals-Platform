"""Add private rental operations, preserving existing records."""
from alembic import op
from sqlalchemy import Uuid, String, Text, Integer, Date, DateTime, JSON, ForeignKey, UniqueConstraint, CheckConstraint, Index, text, Column, func
revision = "20261222_0020"
down_revision = "20261221_0019"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("rental_leads",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("property_id", Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        Column("tenant_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("status", String(24), nullable=False),
        Column("follow_up_notified_at", DateTime(timezone=True), nullable=True),
        Column("next_follow_up_at", DateTime(timezone=True), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("property_id", "tenant_id", name="uq_rental_lead_pair"),
        CheckConstraint("status IN ('new','contacted','visit_scheduled','negotiation','converted','closed')", name="ck_lead_status"),
    )
    op.create_index("ix_rental_leads_property_id", "rental_leads", ["property_id"])
    op.create_index("ix_rental_leads_tenant_id", "rental_leads", ["tenant_id"])
    op.create_table("rental_lead_events",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("lead_id", Uuid(), ForeignKey("rental_leads.id", ondelete="RESTRICT"), nullable=False),
        Column("actor_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("event_type", String(30), nullable=False),
        Column("note", Text(), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    op.create_index("ix_rental_lead_events_lead_id", "rental_lead_events", ["lead_id"])
    op.create_index("ix_rental_lead_events_actor_id", "rental_lead_events", ["actor_id"])
    op.create_table("rental_conversations",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("property_id", Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        Column("tenant_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("owner_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("blocked_by", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("property_id", "tenant_id", "owner_id", name="uq_conversation_pair"),
    )
    op.create_index("ix_rental_conversations_property_id", "rental_conversations", ["property_id"])
    op.create_index("ix_rental_conversations_tenant_id", "rental_conversations", ["tenant_id"])
    op.create_index("ix_rental_conversations_owner_id", "rental_conversations", ["owner_id"])
    op.create_index("ix_rental_conversations_blocked_by", "rental_conversations", ["blocked_by"])
    op.create_table("rental_messages",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("conversation_id", Uuid(), ForeignKey("rental_conversations.id", ondelete="RESTRICT"), nullable=False),
        Column("sender_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("content", Text(), nullable=False),
        Column("read_at", DateTime(timezone=True), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    op.create_index("ix_rental_messages_conversation_id", "rental_messages", ["conversation_id"])
    op.create_index("ix_rental_messages_sender_id", "rental_messages", ["sender_id"])
    op.create_table("property_reports",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("property_id", Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        Column("reporter_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("reason", String(40), nullable=False),
        Column("description", Text(), nullable=False),
        Column("status", String(20), nullable=False),
        Column("resolution", Text(), nullable=True),
        Column("reviewed_by", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("property_id", "reporter_id", name="uq_property_report_pair"),
        CheckConstraint("status IN ('submitted','reviewing','resolved','dismissed')", name="ck_property_report_status"),
    )
    op.create_index("ix_property_reports_property_id", "property_reports", ["property_id"])
    op.create_index("ix_property_reports_reporter_id", "property_reports", ["reporter_id"])
    op.create_index("ix_property_reports_reviewed_by", "property_reports", ["reviewed_by"])
    op.create_table("tenancies",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("property_id", Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        Column("tenant_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("owner_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("monthly_rent_paise", Integer(), nullable=False),
        Column("deposit_paise", Integer(), nullable=False),
        Column("start_date", Date(), nullable=False),
        Column("end_date", Date(), nullable=True),
        Column("due_day", Integer(), nullable=False),
        Column("status", String(20), nullable=False),
        Column("end_requested_at", DateTime(timezone=True), nullable=True),
        Column("tenant_confirmed_at", DateTime(timezone=True), nullable=True),
        Column("terms", Text(), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint("monthly_rent_paise > 0 AND deposit_paise >= 0 AND due_day BETWEEN 1 AND 28", name="ck_tenancy_amounts"),
        CheckConstraint("status IN ('pending','active','declined','withdrawn','ended')", name="ck_tenancy_status"),
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="ck_tenancy_dates"),
    )
    op.create_index("ix_tenancies_property_id", "tenancies", ["property_id"])
    op.create_index("ix_tenancies_tenant_id", "tenancies", ["tenant_id"])
    op.create_index("ix_tenancies_owner_id", "tenancies", ["owner_id"])
    op.create_table("rent_invoices",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("tenancy_id", Uuid(), ForeignKey("tenancies.id", ondelete="RESTRICT"), nullable=False),
        Column("reminder_sent_at", DateTime(timezone=True), nullable=True),
        Column("billing_month", Date(), nullable=False),
        Column("due_date", Date(), nullable=False),
        Column("amount_paise", Integer(), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("tenancy_id", "billing_month", name="uq_invoice_month"),
        CheckConstraint("amount_paise > 0", name="ck_rent_invoice_amount"),
    )
    op.create_index("ix_rent_invoices_tenancy_id", "rent_invoices", ["tenancy_id"])
    op.create_table("rent_payment_records",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("invoice_id", Uuid(), ForeignKey("rent_invoices.id", ondelete="RESTRICT"), nullable=False),
        Column("recorded_by", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("amount_paise", Integer(), nullable=False),
        Column("method", String(20), nullable=False),
        Column("reference", String(120), nullable=True),
        Column("status", String(20), nullable=False),
        Column("paid_at", Date(), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint("amount_paise > 0 AND status IN ('pending','confirmed','declined')", name="ck_rent_payment"),
    )
    op.create_index("ix_rent_payment_records_invoice_id", "rent_payment_records", ["invoice_id"])
    op.create_index("ix_rent_payment_records_recorded_by", "rent_payment_records", ["recorded_by"])
    op.create_table("maintenance_requests",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("tenancy_id", Uuid(), ForeignKey("tenancies.id", ondelete="RESTRICT"), nullable=False),
        Column("reported_by", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("category", String(40), nullable=False),
        Column("description", Text(), nullable=False),
        Column("priority", String(20), nullable=False),
        Column("status", String(20), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        CheckConstraint("status IN ('open','acknowledged','in_progress','resolved')", name="ck_maintenance_status"),
    )
    op.create_index("ix_maintenance_requests_tenancy_id", "maintenance_requests", ["tenancy_id"])
    op.create_index("ix_maintenance_requests_reported_by", "maintenance_requests", ["reported_by"])
    op.create_table("maintenance_events",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("request_id", Uuid(), ForeignKey("maintenance_requests.id", ondelete="RESTRICT"), nullable=False),
        Column("actor_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("event_type", String(30), nullable=False),
        Column("note", Text(), nullable=True),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    op.create_index("ix_maintenance_events_request_id", "maintenance_events", ["request_id"])
    op.create_index("ix_maintenance_events_actor_id", "maintenance_events", ["actor_id"])
    op.create_table("owner_listing_drafts",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("owner_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("data", JSON(), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("owner_id", name="uq_owner_listing_draft"),
    )
    op.create_index("ix_owner_listing_drafts_owner_id", "owner_listing_drafts", ["owner_id"])
    op.create_table("rental_buildings",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("owner_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("name", String(120), nullable=False),
        Column("neighborhood", String(100), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
    )
    op.create_index("ix_rental_buildings_owner_id", "rental_buildings", ["owner_id"])
    op.create_table("rental_building_units",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("building_id", Uuid(), ForeignKey("rental_buildings.id", ondelete="RESTRICT"), nullable=False),
        Column("property_id", Uuid(), ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        Column("unit_label", String(60), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("property_id", name="uq_building_property"),
        UniqueConstraint("building_id", "unit_label", name="uq_building_unit_label"),
    )
    op.create_index("ix_rental_building_units_building_id", "rental_building_units", ["building_id"])
    op.create_index("ix_rental_building_units_property_id", "rental_building_units", ["property_id"])
    op.create_table("rental_reviews",
        Column("id", Uuid(), primary_key=True, nullable=False),
        Column("tenancy_id", Uuid(), ForeignKey("tenancies.id", ondelete="RESTRICT"), nullable=False),
        Column("author_id", Uuid(), ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        Column("rating", Integer(), nullable=False),
        Column("comment", Text(), nullable=False),
        Column("status", String(20), nullable=False),
        Column("created_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        Column("updated_at", DateTime(timezone=True), server_default=func.now(), nullable=False),
        UniqueConstraint("tenancy_id", "author_id", name="uq_tenancy_review"),
        CheckConstraint("rating BETWEEN 1 AND 5 AND status IN ('pending','published','rejected')", name="ck_rental_review"),
    )
    op.create_index("ix_rental_reviews_tenancy_id", "rental_reviews", ["tenancy_id"])
    op.create_index("ix_rental_reviews_author_id", "rental_reviews", ["author_id"])
    op.create_index("uq_active_tenancy_property", "tenancies", ["property_id"], unique=True, postgresql_where=text("status = 'active'"), sqlite_where=text("status = 'active'"))
    op.add_column("rental_requirement_offers", Column("status", String(20), nullable=False, server_default="pending"))
    op.add_column("rental_requirement_offers", Column("responded_at", DateTime(timezone=True), nullable=True))
    op.add_column("rental_requirement_offers", Column("response_note", String(500), nullable=True))
    # Use the first historical contact identifier as the stable backfilled lead ID.
    op.execute(text("""INSERT INTO rental_leads (id, property_id, tenant_id, status, created_at, updated_at)
        SELECT id, property_id, tenant_id, 'new', created_at, created_at FROM (
            SELECT id, property_id, tenant_id, created_at, row_number() OVER (PARTITION BY property_id, tenant_id ORDER BY created_at, id) AS rn
            FROM property_inquiries) ranked WHERE rn = 1"""))
    if op.get_context().dialect.name == "postgresql":
        for table in ['rental_leads', 'rental_lead_events', 'rental_conversations', 'rental_messages', 'property_reports', 'tenancies', 'rent_invoices', 'rent_payment_records', 'maintenance_requests', 'maintenance_events', 'owner_listing_drafts', 'rental_buildings', 'rental_building_units', 'rental_reviews']:
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated")

def downgrade():
    raise RuntimeError("Preserve rental records; use a forward migration.")
