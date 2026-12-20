"""Add explicit upcoming state and private listing history without rewriting existing IDs."""
from alembic import op
import sqlalchemy as sa

revision = "20261220_0012"
down_revision = "20261219_0011"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("properties", sa.Column("availability_upcoming", sa.Boolean(), nullable=False, server_default=sa.false()))
    op.add_column("properties", sa.Column("availability_cycle", sa.Integer(), nullable=False, server_default="1"))
    # A previous expected move-in date is not proof that the current tenant moved.
    # Require a fresh explicit confirmation; leave original dates/records intact.
    op.execute("UPDATE properties SET availability_upcoming = true WHERE rental_status = 'available' AND available_from IS NOT NULL")
    op.create_index("ix_properties_availability_radar", "properties", ["availability_upcoming", "is_active", "availability_expires_at", "available_from"])
    op.create_table("property_lifecycle_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("property_id", sa.Uuid(), sa.ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="SET NULL")),
        sa.Column("event_type", sa.String(40), nullable=False),
        sa.Column("rental_status", sa.String(24), nullable=False),
        sa.Column("upcoming", sa.Boolean(), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False),
        sa.Column("rent_amount", sa.Integer(), nullable=False),
        sa.Column("available_from", sa.Date()),
        sa.Column("confirmed_at", sa.DateTime(timezone=True)),
        sa.Column("verified", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_lifecycle_property_created", "property_lifecycle_events", ["property_id", "created_at"])
    op.create_table("property_interests",
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("property_id", sa.Uuid(), sa.ForeignKey("properties.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_property_interests_property_id", "property_interests", ["property_id"])
    if op.get_context().dialect.name == "postgresql":
        for table in ("property_lifecycle_events", "property_interests"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated")


def downgrade():
    raise RuntimeError("Lifecycle and interest records must be preserved. Use a forward migration.")
