"""Allow unknown facts for admin-managed properties without rewriting existing data."""
from alembic import op

revision = "20261226_0025"
down_revision = "20261226_0024"
branch_labels = None
depends_on = None


def upgrade():
    for field in ("security_deposit", "target_tenant", "furnishing", "full_address"):
        op.alter_column("properties", field, nullable=True)


def downgrade():
    raise RuntimeError("Unknown property facts cannot be safely converted to invented defaults.")
