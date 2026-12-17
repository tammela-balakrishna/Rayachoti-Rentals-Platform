"""Add nullable unique Supabase authentication identity."""
from alembic import op
import sqlalchemy as sa

revision = "20261218_0003"
down_revision = "20261217_0002"
branch_labels = None
depends_on = None


def upgrade():
    op.add_column("users", sa.Column("auth_user_id", sa.Uuid(), nullable=True))
    op.create_unique_constraint("uq_users_auth_user_id", "users", ["auth_user_id"])


def downgrade():
    op.drop_constraint("uq_users_auth_user_id", "users", type_="unique")
    op.drop_column("users", "auth_user_id")
