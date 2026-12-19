"""FastAPI dependency injection helpers for auth and RBAC."""

from collections.abc import Callable
import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User, UserRole
from app.config import settings
from app.utils.security import decode_token
from app.services.supabase_auth import verified_session_claims, enforce_session_policy

bearer_scheme = HTTPBearer(auto_error=False)


async def _resolve_user_from_token(token: str, db: AsyncSession) -> User:
    """Decode access token and load matching User from database."""
    try:
        payload = decode_token(token, expected_type="access")
        user_id = uuid.UUID(str(payload["sub"]))
    except (ValueError, KeyError):
        auth_id, claims = await verified_session_claims(token)
        result = await db.execute(select(User).where(User.auth_user_id == auth_id))
        user = result.scalar_one_or_none()
        if user is None:
            email = claims.get("_verified_email")
            if email:
                matches = (await db.execute(
                    select(User).where(func.lower(User.email) == email).limit(2)
                )).scalars().all()
                if matches:
                    if (len(matches) == 1 and matches[0].role == UserRole.ADMIN
                            and matches[0].auth_user_id is None):
                        # Email is only a lookup hint, never proof of account ownership.
                        # A password session is required before the activation UI is offered.
                        enforce_session_policy(UserRole.FIELD_AGENT, claims)
                        raise HTTPException(403, "Administrator account activation required.")
                    raise HTTPException(409, "Existing application account requires support.")
            raise HTTPException(403, "Application account linking required.")
        if not user.is_active:
            raise HTTPException(403, "Account suspended. Contact support.")
        enforce_session_policy(user.role, claims)
        return user

    result = await db.execute(select(User).where(User.id == user_id))
    user = result.scalar_one_or_none()
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account not found.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not user.is_active:
        raise HTTPException(403, "Account suspended. Contact support.")
    if user.role == UserRole.ADMIN:
        raise HTTPException(403, "Administrator MFA required. Sign in through Supabase.")
    if not settings.ALLOW_LEGACY_AUTH or user.auth_user_id is not None:
        raise HTTPException(401, "Use Supabase sign-in and existing account migration.")
    return user


async def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Require a valid Bearer JWT and return the authenticated User."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication credentials required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    return await _resolve_user_from_token(credentials.credentials, db)


async def get_optional_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
) -> User | None:
    """Return authenticated User if Bearer token is present, otherwise None."""
    if credentials is None or credentials.scheme.lower() != "bearer":
        return None
    return await _resolve_user_from_token(credentials.credentials, db)


def require_roles(*allowed_roles: UserRole) -> Callable[..., User]:
    """Build a FastAPI dependency enforcing role-based access control."""

    async def role_guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to perform this action.",
            )
        return current_user

    return role_guard
