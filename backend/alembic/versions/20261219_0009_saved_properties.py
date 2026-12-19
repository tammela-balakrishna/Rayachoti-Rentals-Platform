"""Add private tenant shortlists and protect discovery tables from the REST API."""
from alembic import op
import sqlalchemy as sa

revision = "20261219_0009"
down_revision = "20261219_0008"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "saved_properties",
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("property_id", sa.Uuid(), sa.ForeignKey("properties.id", ondelete="RESTRICT"), primary_key=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_saved_properties_property", "saved_properties", ["property_id"])
    if op.get_context().dialect.name == "postgresql":
        # FastAPI's existing database role owns these tables. Browser-side
        # Supabase Data API clients must not query or mutate them directly.
        for table in ("saved_properties", "rental_requirements", "rental_requirement_offers"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated")


def downgrade():
    raise RuntimeError("Saved properties contain tenant data; use a forward migration.")
