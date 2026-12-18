"""Allow phone-free administrator accounts without rewriting existing users."""

from alembic import op
import sqlalchemy as sa

revision = "20261218_0005"
down_revision = "20261218_0004"
branch_labels = None
depends_on = None

CONSTRAINT = "ck_users_phone_required_except_admin"
RULE = "phone IS NOT NULL OR (role = 'admin' AND email IS NOT NULL AND NOT is_phone_verified)"


def upgrade():
    # Other roles still require a phone. Existing unique phone constraint remains.
    with op.batch_alter_table("users") as batch:
        batch.alter_column("phone", existing_type=sa.String(20), nullable=True)
        batch.create_check_constraint(CONSTRAINT, RULE)


def downgrade():
    # Refuse to invent phone numbers or delete accounts during rollback.
    if op.get_bind().execute(sa.text("SELECT 1 FROM users WHERE phone IS NULL LIMIT 1")).first():
        raise RuntimeError("Cannot downgrade while phone-free administrators exist.")
    with op.batch_alter_table("users") as batch:
        batch.drop_constraint(CONSTRAINT, type_="check")
        batch.alter_column("phone", existing_type=sa.String(20), nullable=False)
