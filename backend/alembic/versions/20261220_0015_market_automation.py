"""Private digest preferences/issues and forward-only observed market intervals."""
from alembic import op
import sqlalchemy as sa
revision="20261220_0015"
down_revision="20261220_0014"
branch_labels=None
depends_on=None
def upgrade():
    op.add_column("property_lifecycle_events",sa.Column("market_observed",sa.Boolean(),nullable=False,server_default=sa.text("false")))
    op.add_column("property_lifecycle_events",sa.Column("market_until",sa.DateTime(timezone=True)))
    op.create_table("rental_digest_preferences",
        sa.Column("user_id",sa.Uuid(),sa.ForeignKey("users.id",ondelete="RESTRICT"),primary_key=True),
        sa.Column("enabled",sa.Boolean(),nullable=False,server_default=sa.text("false")),
        sa.Column("cadence",sa.String(8),nullable=False,server_default="daily"),
        sa.Column("neighborhood_slug",sa.String(80)),sa.Column("bhk_type",sa.String(32)),
        sa.Column("max_rent",sa.Integer()),sa.Column("amenities",sa.JSON(),nullable=False),
        sa.Column("quiet_start",sa.Integer(),nullable=False),sa.Column("quiet_end",sa.Integer(),nullable=False),
        sa.Column("next_run_at",sa.DateTime(timezone=True)),sa.Column("last_run_at",sa.DateTime(timezone=True)))
    op.create_index("ix_digest_due","rental_digest_preferences",["enabled","next_run_at"])
    op.create_table("rental_digest_issues",
        sa.Column("id",sa.Uuid(),primary_key=True),
        sa.Column("user_id",sa.Uuid(),sa.ForeignKey("users.id",ondelete="RESTRICT"),nullable=False),
        sa.Column("property_ids",sa.JSON(),nullable=False),
        sa.Column("created_at",sa.DateTime(timezone=True),nullable=False,server_default=sa.func.now()))
    op.create_index("ix_digest_user_created","rental_digest_issues",["user_id","created_at"])
    op.create_table("rental_digest_seen",
        sa.Column("user_id",sa.Uuid(),sa.ForeignKey("users.id",ondelete="RESTRICT"),primary_key=True),
        sa.Column("property_id",sa.Uuid(),sa.ForeignKey("properties.id",ondelete="RESTRICT"),primary_key=True),
        sa.Column("cycle",sa.Integer(),primary_key=True))
    if op.get_context().dialect.name=="postgresql":
        for table in ("rental_digest_preferences","rental_digest_issues","rental_digest_seen"):
            op.execute(f"ALTER TABLE {table} ENABLE ROW LEVEL SECURITY")
            op.execute(f"REVOKE ALL ON TABLE {table} FROM PUBLIC, anon, authenticated")
def downgrade():
    raise RuntimeError("Preserve digest and lifecycle records; use a forward migration.")
