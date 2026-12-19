"""Authentication, OTP dispatch/verification, and token issuance services."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import secrets
import asyncio
from sqlalchemy.exc import IntegrityError
import uuid

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.legal import LegalConsent
from app.models.user import User, UserRole
from app.schemas.user import (
    OTPDispatchResponse,
    OTPVerifyRequest,
    TokenResponse,
    UserLoginRequest,
    UserPublicResponse,
    UserSignupRequest,
)
from app.utils.security import (
    create_access_token,
    create_refresh_token,
    decode_token,
    hash_password,
    verify_password,
)

OTP_TTL_SECONDS = 300


@dataclass
class _OTPRecord:
    code: str
    expires_at: datetime
    attempts: int = 0


# Development in-memory OTP store; swap with Redis + MSG91/Twilio/SNS in production.
_OTP_STORE: dict[str, _OTPRecord] = {}


def build_token_response(user: User) -> TokenResponse:
    """Issue access & refresh token pair for a verified user."""
    if not user.is_active:
        raise HTTPException(403, "Account suspended. Contact support.")
    if not settings.ALLOW_LEGACY_AUTH or user.role == UserRole.ADMIN or user.auth_user_id is not None:
        raise HTTPException(403, "Use Supabase sign-in and existing account migration.")
    access_token = create_access_token(user_id=user.id, role=user.role.value)
    refresh_token = create_refresh_token(user_id=user.id, role=user.role.value)
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=UserPublicResponse.model_validate(user),
    )


async def register_user(payload: UserSignupRequest, db: AsyncSession) -> TokenResponse:
    """Create a new tenant or landlord account with normalized Indian mobile number."""
    if not settings.ALLOW_LEGACY_AUTH or settings.ENVIRONMENT != "development":
        raise HTTPException(403, "Register with email authentication.")
    filters = [User.phone == payload.phone]
    if payload.email:
        filters.append(User.email == str(payload.email).lower())

    existing = (await db.execute(select(User).where(or_(*filters)).limit(1))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number or email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        phone=payload.phone,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=await asyncio.to_thread(hash_password, payload.password),
        role=UserRole(payload.role),
        preferred_lang=payload.preferred_lang,
    )
    db.add(user)
    try:
        await db.flush()
        db.add(LegalConsent(user_id=user.id, version=payload.legal_version, language=payload.preferred_lang))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "An account with this phone number or email already exists.") from exc
    await db.refresh(user)
    return build_token_response(user)


async def authenticate_with_password(
    payload: UserLoginRequest, db: AsyncSession
) -> TokenResponse:
    """Authenticate an existing user via phone number and password."""
    if not settings.ALLOW_LEGACY_AUTH:
        raise HTTPException(403, "Use Supabase sign-in and existing account migration.")
    result = await db.execute(select(User).where(User.phone == payload.phone))
    user = result.scalar_one_or_none()
    if user is None or not await asyncio.to_thread(verify_password, payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone number or password.",
        )
    return build_token_response(user)


async def request_otp(phone: str) -> OTPDispatchResponse:
    """Generate and store a 6-digit OTP; returns dev_otp only in local debug mode."""
    if not settings.ALLOW_LEGACY_AUTH or settings.ENVIRONMENT != "development" or not settings.DEBUG:
        raise HTTPException(503, "OTP login is unavailable. Use password login.")
    code = f"{secrets.randbelow(900000) + 100000}"
    _OTP_STORE[phone] = _OTPRecord(
        code=code,
        expires_at=datetime.now(timezone.utc) + timedelta(seconds=OTP_TTL_SECONDS),
    )
    is_dev_debug = settings.ENVIRONMENT == "development" and settings.DEBUG
    return OTPDispatchResponse(
        message="OTP dispatched to your mobile number.",
        phone=phone,
        expires_in_seconds=OTP_TTL_SECONDS,
        dev_otp=code if is_dev_debug else None,
    )


async def verify_otp_and_login(
    payload: OTPVerifyRequest, db: AsyncSession
) -> TokenResponse:
    """Validate OTP and sign in (or auto-register) the user."""
    if not settings.ALLOW_LEGACY_AUTH or settings.ENVIRONMENT != "development" or not settings.DEBUG:
        raise HTTPException(503, "OTP login is unavailable. Use password login.")
    record = _OTP_STORE.get(payload.phone)
    now = datetime.now(timezone.utc)
    if record is not None:
        record.attempts += 1
        if record.attempts > 5 or record.expires_at < now:
            _OTP_STORE.pop(payload.phone, None)
            record = None
    if record is None or not secrets.compare_digest(
        record.code, payload.otp_code.strip()
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired OTP code.",
        )

    _OTP_STORE.pop(payload.phone, None)

    result = await db.execute(select(User).where(User.phone == payload.phone))
    user = result.scalar_one_or_none()
    if user is None:
        if not payload.legal_accepted or not payload.legal_version:
            raise HTTPException(428, "Accept the current legal policies to register.")
        user = User(
            name=(payload.name or "Rayachoti User").strip(),
            phone=payload.phone,
            password_hash=hash_password(secrets.token_urlsafe(24)),
            role=UserRole(payload.role),
            is_phone_verified=True,
        )
        db.add(user)
        await db.flush()
        db.add(LegalConsent(user_id=user.id, version=payload.legal_version, language=payload.preferred_lang))
    else:
        if not user.is_active:
            raise HTTPException(403, "Account suspended. Contact support.")
        if user.auth_user_id is not None:
            raise HTTPException(403, "Use Supabase sign-in for this linked account.")
        user.is_phone_verified = True

    await db.commit()
    await db.refresh(user)
    return build_token_response(user)


async def refresh_user_tokens(refresh_token: str, db: AsyncSession) -> TokenResponse:
    """Validate refresh token and rotate access/refresh JWTs."""
    try:
        payload = decode_token(refresh_token, expected_type="refresh")
        user_id = uuid.UUID(str(payload["sub"]))
    except (ValueError, KeyError) as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired refresh token.",
        ) from exc

    user = (await db.execute(select(User).where(User.id == user_id))).scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
        )
    return build_token_response(user)
