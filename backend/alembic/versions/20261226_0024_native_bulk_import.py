"""Add private native import history and deduplication keys; retain legacy references."""
from alembic import op
import sqlalchemy as sa

revision = "20261226_0024"
down_revision = "20261226_0023"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("property_import_batches",
        sa.Column("id", sa.Uuid(), primary_key=True),
        sa.Column("actor_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("owner_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False),
        sa.Column("imported", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Integer(), nullable=False),
        sa.Column("published", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False))
    op.create_table("property_import_keys",
        sa.Column("fingerprint", sa.String(64), primary_key=True),
        sa.Column("property_id", sa.Uuid(), sa.ForeignKey("properties.id", ondelete="CASCADE"), nullable=False))
    op.create_index("ix_property_import_keys_property_id", "property_import_keys", ["property_id"])
    if op.get_bind().dialect.name == "postgresql":
        for table in ("property_import_batches", "property_import_keys"):
            op.execute(f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON public.{table} FROM PUBLIC")
            for role in ("anon", "authenticated", "rr_release_verifier"):
                op.execute(f"DO $$ BEGIN IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname='{role}') THEN EXECUTE 'REVOKE ALL ON public.{table} FROM {role}'; END IF; END $$")

def downgrade():
    raise RuntimeError("Preserve native import history; use a forward migration.")
