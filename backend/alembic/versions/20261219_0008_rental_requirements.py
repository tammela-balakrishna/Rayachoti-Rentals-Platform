"""Add tenant rental requirements and owner offers; preserve existing records."""
from alembic import op
import sqlalchemy as sa

revision = "20261219_0008"
down_revision = "20261219_0007"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "rental_requirements",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("tenant_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("bhk_type", sa.String(32), nullable=False),
        sa.Column("neighborhood_slug", sa.String(80)),
        sa.Column("max_rent", sa.Integer(), nullable=False),
        sa.Column("move_in_date", sa.Date()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.CheckConstraint("max_rent > 0 AND max_rent <= 10000000", name="ck_requirements_budget"),
    )
    op.create_index("ix_requirements_tenant_created", "rental_requirements", ["tenant_id", "created_at"])
    op.create_index("ix_requirements_open", "rental_requirements", ["closed_at", "expires_at"])
    op.create_table(
        "rental_requirement_offers",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("requirement_id", sa.Uuid(), sa.ForeignKey("rental_requirements.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("property_id", sa.Uuid(), sa.ForeignKey("properties.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("requirement_id", "property_id", name="uq_requirement_offer_property"),
    )
    op.create_index("ix_requirement_offers_property", "rental_requirement_offers", ["property_id"])


def downgrade():
    raise RuntimeError("Rental requests contain user data; use a forward migration.")
