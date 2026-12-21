"""Add a bounded private scheduler heartbeat table."""
from alembic import op
import sqlalchemy as sa

revision = "20261221_0019"
down_revision = "20261221_0018"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "scheduled_job_health",
        sa.Column("job", sa.String(24), primary_key=True),
        sa.Column("status", sa.String(16), nullable=False),
        sa.Column("observed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("duration_ms", sa.Integer(), nullable=False),
        sa.CheckConstraint("job IN ('reminders','digests','push')", name="ck_scheduled_job_name"),
        sa.CheckConstraint("status IN ('success','failed','disabled')", name="ck_scheduled_job_status"),
        sa.CheckConstraint("duration_ms >= 0", name="ck_scheduled_job_duration"),
    )
    if op.get_context().dialect.name == "postgresql":
        op.execute("ALTER TABLE scheduled_job_health ENABLE ROW LEVEL SECURITY")
        op.execute("REVOKE ALL ON TABLE scheduled_job_health FROM PUBLIC, anon, authenticated")


def downgrade():
    raise RuntimeError("Preserve operational heartbeat records; use a forward migration.")
