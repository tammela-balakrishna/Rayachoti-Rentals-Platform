"""Aggregate provider response counters; no prompts or identities."""
from alembic import op
import sqlalchemy as sa
revision="20261220_0016"
down_revision="20261220_0015"
branch_labels=None
depends_on=None
def upgrade():
    op.create_table("rental_provider_usage",
        sa.Column("day",sa.Date(),primary_key=True),
        sa.Column("feature",sa.String(32),primary_key=True),
        sa.Column("source",sa.String(24),primary_key=True),
        sa.Column("responses",sa.Integer(),nullable=False,server_default="0"))
    if op.get_context().dialect.name=="postgresql":
        op.execute("ALTER TABLE rental_provider_usage ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE rental_provider_usage FROM PUBLIC, anon, authenticated")
def downgrade():
    raise RuntimeError("Use a forward migration to preserve usage observations.")
