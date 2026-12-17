"""Validate Supabase identities using the project's Auth server."""
import uuid
from urllib.parse import urlsplit

import httpx
from fastapi import HTTPException

from app.config import settings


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
        async with httpx.AsyncClient(timeout=5.0, follow_redirects=False) as client:
            response = await client.get(
                base + "/auth/v1/user",
                headers={"apikey": settings.SUPABASE_PUBLISHABLE_KEY,
                         "Authorization": "Bearer " + token},
            )
    except httpx.RequestError as exc:
        raise HTTPException(503, "Authentication service temporarily unavailable.") from exc
    if response.status_code in (400, 401, 403, 404):
        raise unauthorized()
    if response.status_code != 200:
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
