"""Add isolated externally sourced rental references. No existing rows changed."""
from alembic import op
import sqlalchemy as sa

revision = "20261226_0022"
down_revision = "20261222_0021"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("external_listings",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("manager_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("source_key", sa.String(80), nullable=False, unique=True),
        sa.Column("source_platform", sa.String(80), nullable=False),
        sa.Column("source_url", sa.String(1000)),
        sa.Column("locality", sa.String(100), nullable=False),
        sa.Column("configuration", sa.String(40), nullable=False),
        sa.Column("property_type", sa.String(40)),
        sa.Column("furnishing", sa.String(40)),
        sa.Column("bathrooms", sa.Integer()),
        sa.Column("area_sqft", sa.Integer()),
        sa.Column("monthly_rent_inr", sa.Integer(), nullable=False),
        sa.Column("deposit_inr", sa.Integer()),
        sa.Column("deposit_approximate", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("representative_image_url", sa.String(1000)),
        sa.Column("rights_confirmed", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("published", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.CheckConstraint("monthly_rent_inr > 0", name="ck_external_rent_positive"),
        sa.CheckConstraint("area_sqft IS NULL OR area_sqft > 0", name="ck_external_area_positive"),
        sa.CheckConstraint("deposit_inr IS NULL OR deposit_inr >= 0", name="ck_external_deposit_nonnegative"),
        sa.CheckConstraint("NOT published OR (rights_confirmed AND source_url IS NOT NULL)", name="ck_external_publish_rights"),
    )
    op.create_index("ix_external_listings_published", "external_listings", ["published"])
    if op.get_context().dialect.name == "postgresql":
        op.execute("ALTER TABLE external_listings ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE external_listings FROM PUBLIC, anon, authenticated")
        op.execute("DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='rr_release_verifier') THEN REVOKE ALL ON TABLE external_listings FROM rr_release_verifier; END IF; END; $$")


def downgrade():
    raise RuntimeError("Preserve external listing records; use a forward migration.")
