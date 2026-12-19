"""User model supporting phone-first authentication and RBAC roles."""

from enum import StrEnum
import uuid
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, CheckConstraint, String, UniqueConstraint, Uuid, text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.models.base import CreatedAtMixin, pg_enum

if TYPE_CHECKING:
    from app.models.field_visit import FieldVerification
    from app.models.inquiry import PropertyInquiry
    from app.models.payment import Payment
    from app.models.property import Property


class UserRole(StrEnum):
    """Platform access roles."""

    TENANT = "tenant"
    LANDLORD = "landlord"
    FIELD_AGENT = "field_agent"
    ADMIN = "admin"


class User(CreatedAtMixin, Base):
    """Registered Rayachoti rental platform user (tenant, landlord, agent, or admin)."""

    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("auth_user_id", name="uq_users_auth_user_id"),
        CheckConstraint(
            "phone IS NOT NULL OR (role = 'admin' AND email IS NOT NULL AND NOT is_phone_verified)",
            name="ck_users_phone_required_except_admin",
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(
        Uuid(as_uuid=True),
        primary_key=True,
        default=uuid.uuid4,
    )
    # Existing accounts remain unlinked until ownership is verified.
    auth_user_id: Mapped[uuid.UUID | None] = mapped_column(Uuid(as_uuid=True), nullable=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(20), unique=True, index=True, nullable=True)
    email: Mapped[str | None] = mapped_column(String(255), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(
        pg_enum(UserRole, "user_role_enum"),
        default=UserRole.TENANT,
        server_default=UserRole.TENANT.value,
        nullable=False,
    )
    is_phone_verified: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        server_default=text("false"),
        nullable=False,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True, server_default=text("true"))
    preferred_lang: Mapped[str] = mapped_column(
        String(5),
        default="en",
        server_default="en",
        nullable=False,
    )

    properties: Mapped[list["Property"]] = relationship(
        back_populates="owner",
        cascade="all, delete-orphan",
    )
    payments: Mapped[list["Payment"]] = relationship(
        back_populates="user",
        cascade="all, delete-orphan",
    )
    inquiries: Mapped[list["PropertyInquiry"]] = relationship(
        back_populates="tenant",
        cascade="all, delete-orphan",
    )
    requested_verifications: Mapped[list["FieldVerification"]] = relationship(
        back_populates="requested_by",
        foreign_keys="FieldVerification.requested_by_id",
    )
    assigned_verifications: Mapped[list["FieldVerification"]] = relationship(
        back_populates="assigned_agent",
        foreign_keys="FieldVerification.assigned_agent_id",
    )
