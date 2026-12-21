"""Add restricted staff audit events without modifying existing rows."""
from alembic import op
import sqlalchemy as sa

revision = "20261221_0018"
down_revision = "20261221_0017"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "admin_audit_events",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_id", sa.Uuid(), nullable=False),
        sa.Column("actor_role", sa.String(24), nullable=False),
        sa.Column("target_id", sa.Uuid(), nullable=False),
        sa.Column("action", sa.String(40), nullable=False),
        sa.Column("fields", sa.JSON(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_admin_audit_created_id", "admin_audit_events", ["created_at", "id"])
    if op.get_context().dialect.name == "postgresql":
        op.execute("ALTER TABLE admin_audit_events ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE admin_audit_events FROM PUBLIC, anon, authenticated")


def downgrade():
    raise RuntimeError("Preserve administrative audit history; use a forward migration.")
