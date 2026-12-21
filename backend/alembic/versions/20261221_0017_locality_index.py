"""Case-insensitive locality lookup; additive index, no record changes."""
from alembic import op
import sqlalchemy as sa

revision = "20261221_0017"
down_revision = "20261220_0016"
branch_labels = None
depends_on = None


def upgrade():
    op.create_index("ix_properties_neighborhood_lower", "properties", [sa.text("lower(neighborhood)")])


def downgrade():
    op.drop_index("ix_properties_neighborhood_lower", table_name="properties")
