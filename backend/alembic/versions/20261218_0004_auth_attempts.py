"""Add distributed credential-attempt counters without modifying existing records."""
from alembic import op
import sqlalchemy as sa

revision = "20261218_0004"
down_revision = "20261218_0003"
branch_labels = None
depends_on = None

def upgrade():
    op.create_table("auth_attempts",
        sa.Column("key", sa.String(64), primary_key=True),
        sa.Column("window", sa.BigInteger(), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False))
    op.create_index("ix_auth_attempts_window", "auth_attempts", ["window"])
    if op.get_bind().dialect.name == "postgresql":
        op.execute("ALTER TABLE auth_attempts ENABLE ROW LEVEL SECURITY")

def downgrade():
    op.drop_index("ix_auth_attempts_window", table_name="auth_attempts")
    op.drop_table("auth_attempts")
