"""Add account suspension and explicit listing freshness deadlines; preserve all rows."""
from datetime import datetime, timedelta, timezone
from alembic import op
import sqlalchemy as sa

revision = "20261219_0006"
down_revision = "20261218_0005"
branch_labels = None
depends_on = None

def upgrade():
    op.add_column("users", sa.Column("is_active", sa.Boolean(), nullable=False, server_default=sa.true()))
    op.add_column("properties", sa.Column("availability_confirmed_at", sa.DateTime(timezone=True), nullable=True))
    op.add_column("properties", sa.Column("availability_expires_at", sa.DateTime(timezone=True), nullable=True))
    # Existing listings receive a grace period, not a fabricated owner confirmation.
    grace = datetime.now(timezone.utc) + timedelta(days=30)
    properties = sa.table("properties", sa.column("availability_expires_at", sa.DateTime(timezone=True)),
                          sa.column("plan_expires_at", sa.DateTime(timezone=True)), sa.column("plan_tier", sa.String()))
    op.get_bind().execute(properties.update().values(availability_expires_at=grace))
    op.get_bind().execute(properties.update().where(sa.cast(properties.c.plan_tier, sa.String()) == "Free", properties.c.plan_expires_at.is_(None)).values(plan_expires_at=grace))

    op.get_bind().execute(properties.update().where(sa.cast(properties.c.plan_tier, sa.String()) != "Free", properties.c.plan_expires_at.is_(None)).values(plan_expires_at=datetime.now(timezone.utc)))

def downgrade():
    raise RuntimeError("Refusing to remove suspension/freshness records; use a forward migration.")
