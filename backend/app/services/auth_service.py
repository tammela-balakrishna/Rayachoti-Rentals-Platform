"""Authentication, OTP dispatch/verification, and token issuance services."""

from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
import secrets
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


# Development in-memory OTP store; swap with Redis + MSG91/Twilio/SNS in production.
_OTP_STORE: dict[str, _OTPRecord] = {}


def build_token_response(user: User) -> TokenResponse:
    """Issue access & refresh token pair for a verified user."""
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
    filters = [User.phone == payload.phone]
    if payload.email:
        filters.append(User.email == str(payload.email).lower())

    existing = (await db.execute(select(User).where(or_(*filters)))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="An account with this phone number or email already exists.",
        )

    user = User(
        name=payload.name.strip(),
        phone=payload.phone,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        role=UserRole(payload.role),
        preferred_lang=payload.preferred_lang,
    )
    db.add(user)
    await db.flush()
    db.add(LegalConsent(user_id=user.id, version=payload.legal_version, language=payload.preferred_lang))
    await db.commit()
    await db.refresh(user)
    return build_token_response(user)


async def authenticate_with_password(
    payload: UserLoginRequest, db: AsyncSession
) -> TokenResponse:
    """Authenticate an existing user via phone number and password."""
    result = await db.execute(select(User).where(User.phone == payload.phone))
    user = result.scalar_one_or_none()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid phone number or password.",
        )
    return build_token_response(user)


async def request_otp(phone: str) -> OTPDispatchResponse:
    """Generate and store a 6-digit OTP; returns dev_otp only in local debug mode."""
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
    record = _OTP_STORE.get(payload.phone)
    now = datetime.now(timezone.utc)
    if record is None or record.expires_at < now or not secrets.compare_digest(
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
