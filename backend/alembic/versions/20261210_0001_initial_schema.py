"""Initial schema for Rayachoti Rentals Platform.

Revision ID: 20261210_0001
Revises:
Create Date: 2026-12-10
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "20261210_0001"
down_revision: Union[str, Sequence[str], None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    user_role_enum = sa.Enum(
        "tenant", "landlord", "field_agent", "admin", name="user_role_enum"
    )
    bhk_type_enum = sa.Enum(
        "1BHK", "2BHK", "3BHK", "4BHK+", "Shop", "Commercial", name="bhk_type_enum"
    )
    target_tenant_enum = sa.Enum(
        "Family", "Bachelors", "Students", "Any", name="target_tenant_enum"
    )
    furnishing_enum = sa.Enum(
        "Unfurnished", "Semi-Furnished", "Fully Furnished", name="furnishing_enum"
    )
    plan_tier_enum = sa.Enum("Free", "Boost", "Assisted", name="plan_tier_enum")
    plan_purchase_tier_enum = sa.Enum(
        "Boost", "Assisted", name="plan_purchase_tier_enum"
    )
    payment_status_enum = sa.Enum(
        "Pending", "Completed", "Failed", name="payment_status_enum"
    )
    inquiry_type_enum = sa.Enum(
        "phone_reveal", "whatsapp", "callback", name="inquiry_type_enum"
    )
    field_verification_status_enum = sa.Enum(
        "Requested",
        "Assigned",
        "Visited",
        "Verified",
        "Rejected",
        name="field_verification_status_enum",
    )

    op.create_table(
        "users",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(120), nullable=False),
        sa.Column("phone", sa.String(20), nullable=False),
        sa.Column("email", sa.String(255), nullable=True),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column(
            "role",
            user_role_enum,
            nullable=False,
            server_default="tenant",
        ),
        sa.Column(
            "is_phone_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "preferred_lang",
            sa.String(5),
            nullable=False,
            server_default="en",
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.UniqueConstraint("phone"),
        sa.UniqueConstraint("email"),
    )
    op.create_index("ix_users_phone", "users", ["phone"], unique=True)

    op.create_table(
        "properties",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "owner_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("slug", sa.String(220), nullable=False),
        sa.Column("title", sa.String(180), nullable=False),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("rent_amount", sa.Integer(), nullable=False),
        sa.Column("security_deposit", sa.Integer(), nullable=False),
        sa.Column("bhk_type", bhk_type_enum, nullable=False),
        sa.Column(
            "target_tenant",
            target_tenant_enum,
            nullable=False,
            server_default="Any",
        ),
        sa.Column(
            "furnishing",
            furnishing_enum,
            nullable=False,
            server_default="Unfurnished",
        ),
        sa.Column("neighborhood", sa.String(100), nullable=False),
        sa.Column("landmark", sa.String(160), nullable=True),
        sa.Column("full_address", sa.Text(), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=True),
        sa.Column("longitude", sa.Float(), nullable=True),
        sa.Column(
            "images",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column("video_url", sa.String(500), nullable=True),
        sa.Column(
            "amenities",
            sa.JSON().with_variant(postgresql.JSONB(), "postgresql"),
            nullable=False,
        ),
        sa.Column(
            "is_verified",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column(
            "plan_tier",
            plan_tier_enum,
            nullable=False,
            server_default="Free",
        ),
        sa.Column(
            "is_active",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("plan_expires_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "view_count",
            sa.Integer(),
            nullable=False,
            server_default=sa.text("0"),
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("rent_amount > 0", name="ck_properties_rent_positive"),
        sa.CheckConstraint(
            "security_deposit >= 0", name="ck_properties_deposit_non_negative"
        ),
        sa.UniqueConstraint("slug"),
    )
    op.create_index("ix_properties_owner_id", "properties", ["owner_id"])
    op.create_index("ix_properties_slug", "properties", ["slug"], unique=True)
    op.create_index("ix_properties_neighborhood", "properties", ["neighborhood"])
    op.create_index(
        "ix_properties_search_priority",
        "properties",
        ["is_active", "plan_tier", "neighborhood", "bhk_type", "rent_amount"],
    )
    op.create_index(
        "ix_properties_owner_active",
        "properties",
        ["owner_id", "is_active"],
    )

    op.create_table(
        "payments",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "property_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("properties.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "user_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("razorpay_order_id", sa.String(100), nullable=False),
        sa.Column("razorpay_payment_id", sa.String(100), nullable=True),
        sa.Column("razorpay_signature", sa.String(255), nullable=True),
        sa.Column("amount", sa.Integer(), nullable=False),
        sa.Column("currency", sa.String(10), nullable=False, server_default="INR"),
        sa.Column("plan_purchased", plan_purchase_tier_enum, nullable=False),
        sa.Column("plan_duration_days", sa.Integer(), nullable=False),
        sa.Column(
            "status",
            payment_status_enum,
            nullable=False,
            server_default="Pending",
        ),
        sa.Column("failure_reason", sa.String(255), nullable=True),
        sa.Column("paid_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.CheckConstraint("amount > 0", name="ck_payments_amount_positive"),
        sa.CheckConstraint(
            "plan_duration_days > 0", name="ck_payments_duration_positive"
        ),
        sa.UniqueConstraint("razorpay_order_id"),
        sa.UniqueConstraint("razorpay_payment_id"),
    )
    op.create_index("ix_payments_property_id", "payments", ["property_id"])
    op.create_index("ix_payments_user_id", "payments", ["user_id"])
    op.create_index(
        "ix_payments_razorpay_order_id", "payments", ["razorpay_order_id"], unique=True
    )

    op.create_table(
        "property_inquiries",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "property_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("properties.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "tenant_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "inquiry_type",
            inquiry_type_enum,
            nullable=False,
            server_default="phone_reveal",
        ),
        sa.Column("message", sa.Text(), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_property_inquiries_property_id", "property_inquiries", ["property_id"]
    )
    op.create_index(
        "ix_property_inquiries_tenant_id", "property_inquiries", ["tenant_id"]
    )

    op.create_table(
        "field_verifications",
        sa.Column("id", sa.Uuid(as_uuid=True), primary_key=True),
        sa.Column(
            "property_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("properties.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "requested_by_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column(
            "assigned_agent_id",
            sa.Uuid(as_uuid=True),
            sa.ForeignKey("users.id", ondelete="SET NULL"),
            nullable=True,
        ),
        sa.Column(
            "status",
            field_verification_status_enum,
            nullable=False,
            server_default="Requested",
        ),
        sa.Column("visit_notes", sa.Text(), nullable=True),
        sa.Column("scheduled_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("completed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        ),
    )
    op.create_index(
        "ix_field_verifications_property_id", "field_verifications", ["property_id"]
    )
    op.create_index(
        "ix_field_verifications_assigned_agent_id",
        "field_verifications",
        ["assigned_agent_id"],
    )


def downgrade() -> None:
    op.drop_table("field_verifications")
    op.drop_table("property_inquiries")
    op.drop_table("payments")
    op.drop_table("properties")
    op.drop_table("users")
    for enum_name in (
        "field_verification_status_enum",
        "inquiry_type_enum",
        "payment_status_enum",
        "plan_purchase_tier_enum",
        "plan_tier_enum",
        "furnishing_enum",
        "target_tenant_enum",
        "bhk_type_enum",
        "user_role_enum",
    ):
        sa.Enum(name=enum_name).drop(op.get_bind(), checkfirst=True)
