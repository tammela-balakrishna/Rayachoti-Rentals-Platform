"""Private listing alerts, notifications and optional FCM device registrations."""
from alembic import op
import sqlalchemy as sa

revision = "20261219_0011"
down_revision = "20261219_0010"
branch_labels = None
depends_on = None


def user_fk(**kw):
    return sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="RESTRICT"), nullable=False, **kw)


def created():
    return sa.Column("created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now())


def upgrade():
    op.create_table("listing_alerts", user_fk(primary_key=True),
        sa.Column("enabled", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("neighborhood_slug", sa.String(80)), sa.Column("bhk_type", sa.String(32)), sa.Column("max_rent", sa.Integer()))
    op.create_table("notifications", sa.Column("id", sa.Uuid(), primary_key=True), user_fk(),
        sa.Column("event_key", sa.String(160), nullable=False), sa.Column("kind", sa.String(40), nullable=False),
        sa.Column("path", sa.String(260), nullable=False), sa.Column("read_at", sa.DateTime(timezone=True)),
        sa.Column("push_done", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("push_attempts", sa.Integer(), nullable=False, server_default="0"), created(),
        sa.UniqueConstraint("user_id", "event_key", name="uq_notification_event"))
    op.create_index("ix_notification_user_created", "notifications", ["user_id", "created_at"])
    op.create_index("ix_notification_push", "notifications", ["push_done", "created_at"])
    op.create_table("push_devices", sa.Column("token", sa.String(512), primary_key=True), user_fk(), created())
    op.create_index("ix_push_devices_user_id", "push_devices", ["user_id"])
    if op.get_context().dialect.name == "postgresql":
        for name in ("listing_alerts", "notifications", "push_devices"):
            op.execute(f"ALTER TABLE {name} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {name} FROM PUBLIC, anon, authenticated")


def downgrade():
    raise RuntimeError("Notification history must be retained; use a forward migration.")
