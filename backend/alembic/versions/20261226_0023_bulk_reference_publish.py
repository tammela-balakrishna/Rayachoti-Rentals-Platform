"""Permit admin-attested unverified references without a source URL; preserve records."""
from alembic import op

revision = "20261226_0023"
down_revision = "20261226_0022"
branch_labels = None
depends_on = None


def upgrade():
    with op.batch_alter_table("external_listings") as batch:
        batch.drop_constraint("ck_external_publish_rights", type_="check")
        batch.create_check_constraint("ck_external_publish_rights", "NOT published OR rights_confirmed")


def downgrade():
    raise RuntimeError("Preserve published references; use a forward migration.")
