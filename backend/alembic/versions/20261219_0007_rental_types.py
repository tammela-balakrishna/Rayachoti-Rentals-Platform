"""Extend rental configuration types without updating or deleting existing rows."""

from alembic import op

revision = "20261219_0007"
down_revision = "20261219_0006"
branch_labels = None
depends_on = None

NEW_TYPES = ("Single Room", "Studio / 1RK", "PG / Hostel", "Office", "Godown")


def upgrade():
    # PostgreSQL native enum additions are additive; do not use these values
    # until the migration has committed. SQLite's original enum is VARCHAR.
    if op.get_context().dialect.name == "postgresql":
        for value in NEW_TYPES:
            op.execute(f"ALTER TYPE bhk_type_enum ADD VALUE IF NOT EXISTS '{value}'")


def downgrade():
    raise RuntimeError("Removing rental types could invalidate existing listings; use a forward migration.")
