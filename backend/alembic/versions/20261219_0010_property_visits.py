"""Add rental status and private visit scheduling records without changing existing IDs."""
from alembic import op
import sqlalchemy as sa

revision = "20261219_0010"
down_revision = "20261219_0009"
branch_labels = None
depends_on = None


def timestamps():
    return [sa.Column(name, sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())
            for name in ("created_at", "updated_at")]


def upgrade():
    op.add_column("properties", sa.Column("rental_status", sa.String(24),
        sa.CheckConstraint("rental_status IN ('available','rented','temporarily_unavailable')", name="ck_properties_rental_status"),
        nullable=False, server_default="available"))
    op.add_column("properties", sa.Column("available_from", sa.Date(), nullable=True))
    op.create_table("property_visit_slots",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("property_id", sa.Uuid(), sa.ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("starts_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("is_open", sa.Boolean(), nullable=False, server_default=sa.true()),
        *timestamps(), sa.UniqueConstraint("owner_id", "starts_at", name="uq_visit_owner_time"))
    op.create_index("ix_visit_property_time", "property_visit_slots", ["property_id", "starts_at"])
    op.create_table("property_visit_bookings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("slot_id", sa.Uuid(), sa.ForeignKey("property_visit_slots.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("status", sa.String(16), nullable=False, server_default="pending"),
        *timestamps(), sa.CheckConstraint("status IN ('pending','confirmed','rejected','cancelled','completed','no_show')", name="ck_visit_booking_status"))
    active = sa.text("status IN ('pending','confirmed')")
    op.create_index("uq_visit_active_slot", "property_visit_bookings", ["slot_id"], unique=True, postgresql_where=active, sqlite_where=active)
    op.create_index("ix_property_visit_bookings_slot_id", "property_visit_bookings", ["slot_id"])
    op.create_index("ix_visit_tenant", "property_visit_bookings", ["tenant_id"])
    if op.get_context().dialect.name == "postgresql":
        for table in ("property_visit_slots", "property_visit_bookings"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated")


def downgrade():
    raise RuntimeError("Visit history must be retained; use a forward migration.")
