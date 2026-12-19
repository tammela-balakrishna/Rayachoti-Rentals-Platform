"""Pydantic schemas for authentication, OTP, and user profiles."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator

from app.models.user import UserRole
from app.utils.security import normalize_phone


def validate_password_bytes(value: str) -> str:
    if len(value.encode("utf-8")) > 72:
        raise ValueError("Password must not exceed 72 UTF-8 bytes.")
    return value


class UserSignupRequest(BaseModel):
    """Public account creation payload (restricted to tenant or landlord roles)."""

    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=10, max_length=20)
    email: EmailStr | None = None
    password: str = Field(min_length=6, max_length=128)
    role: Literal[UserRole.TENANT, UserRole.LANDLORD] = UserRole.TENANT
    preferred_lang: Literal["en", "te"] = "en"
    legal_version: Literal["2026-12-17.1"]
    legal_accepted: Literal[True]

    _password_bytes = field_validator("password")(validate_password_bytes)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone(value)


class UserLoginRequest(BaseModel):
    """Phone + password login payload."""

    phone: str = Field(min_length=10, max_length=20)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone(value)


class SupabaseLinkRequest(BaseModel):
    """Legacy proof: mobile + password, or verified email + password for admins only."""

    phone: str | None = Field(default=None, min_length=10, max_length=20)
    password: str = Field(min_length=1, max_length=128)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_phone(value) if value is not None else None

    _password_bytes = field_validator("password")(validate_password_bytes)


class OTPRequest(BaseModel):
    """Request an SMS/WhatsApp OTP for phone-first login."""

    phone: str = Field(min_length=10, max_length=20)

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone(value)


class OTPVerifyRequest(BaseModel):
    """Verify phone OTP and optionally auto-create account on first login."""

    phone: str = Field(min_length=10, max_length=20)
    otp_code: str = Field(min_length=4, max_length=8)
    legal_version: Literal["2026-12-17.1"] | None = None
    legal_accepted: Literal[True] | None = None
    preferred_lang: Literal["en", "te"] = "en"
    name: str | None = Field(default=None, min_length=2, max_length=120)
    role: Literal[UserRole.TENANT, UserRole.LANDLORD] = UserRole.TENANT

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str) -> str:
        return normalize_phone(value)


class RefreshTokenRequest(BaseModel):
    """Refresh access token payload."""

    refresh_token: str = Field(min_length=10)


class UserPublicResponse(BaseModel):
    """Safe user profile serialized to clients."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    phone: str | None
    email: str | None
    role: UserRole
    is_phone_verified: bool
    preferred_lang: str
    created_at: datetime
    is_active: bool = True


class TokenResponse(BaseModel):
    """JWT access and refresh token bundle with authenticated user profile."""

    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    expires_in: int
    user: UserPublicResponse


class OTPDispatchResponse(BaseModel):
    """OTP request acknowledgement."""

    message: str
    phone: str
    expires_in_seconds: int
    dev_otp: str | None = None


class AdminUserStatsResponse(UserPublicResponse):
    """Admin-facing user row with role-relevant activity counts."""

    property_count: int = 0
    inquiry_count: int = 0
    assigned_verification_count: int = 0


class AdminUserCreateRequest(BaseModel):
    """Admin endpoint payload to create a Field Assistant, Owner, Tenant, or Admin."""

    name: str = Field(min_length=2, max_length=120)
    phone: str | None = Field(default=None, min_length=10, max_length=20)
    email: EmailStr | None = None
    password: str = Field(min_length=6, max_length=128)
    role: UserRole = UserRole.FIELD_AGENT
    is_phone_verified: bool = True

    _password_bytes = field_validator("password")(validate_password_bytes)
    preferred_lang: Literal["en", "te"] = "en"

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, value: str | None) -> str | None:
        return normalize_phone(value) if value is not None else None

    @model_validator(mode="after")
    def validate_contact(self):
        if self.phone is None:
            if self.role != UserRole.ADMIN:
                raise ValueError("Mobile number is required for non-admin accounts.")
            if not self.email:
                raise ValueError("Administrators require a registered email.")
            self.is_phone_verified = False
        return self


class AdminUserUpdateRequest(BaseModel):
    """Admin partial update payload for user profile, role, verification, or password."""

    name: str | None = Field(default=None, min_length=2, max_length=120)
    email: EmailStr | None = None
    role: UserRole | None = None
    is_phone_verified: bool | None = None
    preferred_lang: Literal["en", "te"] | None = None
    is_active: bool | None = None
    new_password: str | None = Field(default=None, min_length=6, max_length=128)

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, value: str | None) -> str | None:
        return validate_password_bytes(value) if value is not None else None


class AdminOverviewResponse(BaseModel):
    """Platform-wide counts displayed in the Admin Dashboard."""

    total_users: int
    tenants_count: int
    landlords_count: int
    field_agents_count: int
    admins_count: int
    total_properties: int
    verified_properties: int
    pending_verifications: int


class SupabaseOnboardingRequest(BaseModel):
    role: Literal[UserRole.TENANT, UserRole.LANDLORD] = UserRole.TENANT
    name: str = Field(min_length=2, max_length=120)
    phone: str = Field(min_length=10, max_length=20)
    preferred_lang: Literal["en", "te"] = "en"
    legal_version: Literal["2026-12-17.1"]
    legal_accepted: Literal[True]

    _phone = field_validator("phone")(normalize_phone)
