"""Add legal consent and grievance records."""
from alembic import op
import sqlalchemy as sa
revision = "20261217_0002"
down_revision = "20261210_0001"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("legal_consents",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("version", sa.String(32), nullable=False),
        sa.Column("language", sa.String(5), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "version"))
    op.create_index("ix_legal_consents_user_id", "legal_consents", ["user_id"])
    op.create_table("grievances",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("category", sa.String(32), nullable=False),
        sa.Column("description", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False),
        sa.Column("resolution", sa.Text()),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_index("ix_grievances_user_id", "grievances", ["user_id"])
    if op.get_bind().dialect.name == "postgresql":
        for table in ("legal_consents", "grievances"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM anon, authenticated")

def downgrade():
    op.drop_table("grievances")
    op.drop_table("legal_consents")
