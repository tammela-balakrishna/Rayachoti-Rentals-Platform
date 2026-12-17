"""Password hashing (bcrypt), phone normalization, and JWT helpers (PyJWT)."""

from datetime import datetime, timedelta, timezone
import re
from typing import Any
import uuid

import bcrypt
import jwt
from jwt import InvalidTokenError

from app.config import settings

PHONE_DIGITS_RE = re.compile(r"\D+")


def normalize_phone(phone: str) -> str:
    """Normalize Indian mobile numbers into E.164 (+91XXXXXXXXXX) format."""
    digits = PHONE_DIGITS_RE.sub("", phone.strip())
    if len(digits) == 10 and digits[0] in {"6", "7", "8", "9"}:
        return f"+91{digits}"
    if len(digits) == 12 and digits.startswith("91") and digits[2] in {"6", "7", "8", "9"}:
        return f"+{digits}"
    if len(digits) == 11 and digits.startswith("0") and digits[1] in {"6", "7", "8", "9"}:
        return f"+91{digits[1:]}"
    raise ValueError("Enter a valid 10-digit Indian mobile number.")


def hash_password(password: str) -> str:
    """Hash a plaintext password using bcrypt."""
    salt = bcrypt.gensalt(rounds=12)
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def verify_password(plain_password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored bcrypt hash."""
    try:
        return bcrypt.checkpw(plain_password.encode("utf-8"), password_hash.encode("utf-8"))
    except (ValueError, TypeError):
        return False


def _create_token(
    user_id: uuid.UUID,
    role: str,
    token_type: str,
    expires_delta: timedelta,
) -> str:
    """Create a signed JWT token with standard claims."""
    now = datetime.now(timezone.utc)
    payload: dict[str, Any] = {
        "sub": str(user_id),
        "jti": str(uuid.uuid4()),
        "role": role,
        "token_type": token_type,
        "iat": now,
        "exp": now + expires_delta,
    }
    return jwt.encode(payload, settings.JWT_SECRET_KEY, algorithm=settings.JWT_ALGORITHM)


def create_access_token(user_id: uuid.UUID, role: str) -> str:
    """Issue a short-lived JWT access token."""
    return _create_token(
        user_id=user_id,
        role=role,
        token_type="access",
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES),
    )


def create_refresh_token(user_id: uuid.UUID, role: str) -> str:
    """Issue a longer-lived JWT refresh token."""
    return _create_token(
        user_id=user_id,
        role=role,
        token_type="refresh",
        expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
    )


def decode_token(token: str, expected_type: str = "access") -> dict[str, Any]:
    """Decode and validate JWT signature, expiration, and token type."""
    try:
        payload = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
            options={"require": ["sub", "iat", "exp", "token_type"]},
        )
    except InvalidTokenError as exc:
        raise ValueError("Invalid or expired authentication token.") from exc

    if payload.get("token_type") != expected_type or not payload.get("sub"):
        raise ValueError("Invalid token type or subject.")
    return payload
