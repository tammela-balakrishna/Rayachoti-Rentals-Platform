"""Extend private rental operations; preserve existing agreements and invoices."""
from alembic import op
import sqlalchemy as sa

revision = "20261222_0021"
down_revision = "20261222_0020"
branch_labels = None
depends_on = None


def upgrade():
    # Existing tenancies are manual until the owner explicitly enables recurring invoices.
    op.add_column("tenancies", sa.Column("auto_invoice_enabled", sa.Boolean(), nullable=False, server_default=sa.false()))
    # Past confirmations are not fabricated. Legacy exports are marked as current records.
    op.add_column("tenancies", sa.Column("agreement_snapshot", sa.JSON(), nullable=True))
    op.create_table(
        "maintenance_attachments",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("request_id", sa.Uuid(), sa.ForeignKey("maintenance_requests.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("uploader_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("public_id", sa.String(255), nullable=False),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("format", sa.String(12), nullable=True),
        sa.Column("size_bytes", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()),
        sa.UniqueConstraint("public_id", name="uq_maintenance_attachment_public_id"),
        sa.CheckConstraint("status IN ('pending','ready')", name="ck_maintenance_attachment_status"),
        sa.CheckConstraint("size_bytes IS NULL OR (size_bytes > 0 AND size_bytes <= 5242880)", name="ck_maintenance_attachment_size"),
    )
    op.create_index("ix_maintenance_attachments_request_id", "maintenance_attachments", ["request_id"])
    op.create_index("ix_maintenance_attachments_uploader_id", "maintenance_attachments", ["uploader_id"])
    if op.get_context().dialect.name == "postgresql":
        op.execute("ALTER TABLE maintenance_attachments ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE maintenance_attachments FROM PUBLIC, anon, authenticated")


def downgrade():
    raise RuntimeError("Preserve rental records; use a forward migration.")
