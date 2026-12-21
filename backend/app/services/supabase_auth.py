"""Validate Supabase identities using the project's Auth server."""
import asyncio
import logging
import ssl
import uuid
from functools import lru_cache
from urllib.parse import urlsplit

import certifi
import httpx
from fastapi import HTTPException

from app.config import settings


logger = logging.getLogger(__name__)


@lru_cache(maxsize=1)
def _auth_tls_context() -> ssl.SSLContext:
    """Trust public HTTPS CAs independently of the PostgreSQL SSL_CERT_FILE."""
    return ssl.create_default_context(cafile=certifi.where())


def _tls_failure(exc: BaseException) -> bool:
    # HTTPX wraps socket/TLS errors in httpcore and HTTPX exceptions.
    cause: BaseException | None = exc
    seen: set[int] = set()
    while cause is not None and id(cause) not in seen:
        seen.add(id(cause))
        if isinstance(cause, ssl.SSLCertVerificationError):
            return True
        cause = cause.__cause__ or cause.__context__
    return False


def unauthorized():
    return HTTPException(401, "Invalid or expired authentication token.",
                         headers={"WWW-Authenticate": "Bearer"})


async def verify_supabase_user(token: str) -> tuple[uuid.UUID, str]:
    base = settings.SUPABASE_URL.rstrip("/")
    if not base or not settings.SUPABASE_PUBLISHABLE_KEY:
        raise unauthorized()
    parsed = urlsplit(base)
    if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path or parsed.query or parsed.fragment:
        raise HTTPException(503, "Authentication service is not configured correctly.")
    try:
        async with asyncio.timeout(6), httpx.AsyncClient(
            timeout=5.0, follow_redirects=False, verify=_auth_tls_context(), trust_env=False
        ) as client:
            response = await client.get(
                base + "/auth/v1/user",
                headers={"apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                         "Authorization": "Bearer " + token},
            )
    except (httpx.RequestError, OSError, TimeoutError) as exc:
        # Do not log tokens, API keys, request headers, user records, or upstream bodies.
        logger.warning(
            "Supabase Auth connection failed: error_type=%s tls_certificate_error=%s",
            type(exc).__name__, _tls_failure(exc),
        )
        raise HTTPException(503, "Authentication service temporarily unavailable.") from exc
    if response.status_code in (400, 401, 403, 404):
        raise unauthorized()
    if response.status_code != 200:
        logger.warning("Supabase Auth upstream HTTP status=%s", response.status_code)
        raise HTTPException(503, "Authentication service temporarily unavailable.")
    try:
        user = response.json()
        if user.get("is_anonymous") or user.get("role") != "authenticated" or not user.get("email_confirmed_at"):
            raise unauthorized()
        email = user.get("email")
        if not isinstance(email, str) or not email.strip():
            raise unauthorized()
        return uuid.UUID(user["id"]), email.strip().lower()
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise unauthorized() from exc


async def verify_supabase_identity(token: str) -> uuid.UUID:
    identity, _ = await verify_supabase_user(token)
    return identity


async def verified_session_claims(token: str) -> tuple[uuid.UUID, dict]:
    """Read claims only after the exact token has been validated by Supabase Auth."""
    import jwt
    from datetime import datetime, timezone
    identity, verified_email = await verify_supabase_user(token)
    try:
        claims = jwt.decode(token, options={"verify_signature": False})
        audience = claims.get("aud")
        if (uuid.UUID(str(claims["sub"])) != identity
            or claims.get("iss") != settings.SUPABASE_URL.rstrip("/") + "/auth/v1"
            or not (audience == "authenticated" or isinstance(audience, list) and "authenticated" in audience)
            or not isinstance(claims.get("exp"), (int, float))
            or claims["exp"] <= datetime.now(timezone.utc).timestamp()
            or claims.get("role") != "authenticated"):
            raise unauthorized()
        # Source from the verified Auth user response, not browser metadata or stale claims.
        claims["_verified_email"] = verified_email
        return identity, claims
    except (jwt.InvalidTokenError, ValueError, KeyError, TypeError) as exc:
        raise unauthorized() from exc


def enforce_session_policy(role, claims: dict) -> None:
    from app.models.user import UserRole
    amr = claims.get("amr")
    if not isinstance(amr, list):
        raise HTTPException(403, "Unsupported authentication method.")
    methods = {item.get("method") for item in amr if isinstance(item, dict)
               and isinstance(item.get("method"), str)}
    # Public accounts may use Google OAuth or password. Staff must use password.
    # Email OTP is for confirmation only; administrators still require TOTP (aal2).
    allowed = {"password", "oauth", "totp"} if role in (UserRole.TENANT, UserRole.LANDLORD) else {"password", "totp"}
    if not methods or not methods <= allowed or not methods.intersection(allowed - {"totp"}):
        raise HTTPException(403, "This account requires an approved sign-in method.")
    if role == UserRole.ADMIN and (claims.get("aal") != "aal2" or "totp" not in methods):
        raise HTTPException(403, "Administrator MFA required.")
