"""Explicit read-only external checks. No payment, generated content or push delivery."""
import argparse
import asyncio
import re
import ssl
from urllib.parse import urlsplit

import certifi
import httpx

from app.config import settings
from app.database import engine, verify_db_connection
from app.services.push_service import access_token, service_account

NAMES = ("database", "supabase", "gemini", "firebase", "razorpay")


def trusted_https_origin(value: str) -> str:
    url = urlsplit(value)
    if (url.scheme != "https" or not url.hostname or url.username or url.password
            or url.path not in ("", "/") or url.query or url.fragment):
        raise ValueError("Invalid HTTPS origin")
    return value.rstrip("/")


async def checked(response):
    # Never print response bodies, URLs, headers, credential paths or exceptions.
    return f"ok ({response.status_code})" if response.is_success else f"failed (HTTP {response.status_code})"


async def probe(name, client):
    if name == "database":
        return "ok (SELECT 1)" if await verify_db_connection() else "failed"
    if name == "supabase":
        if not settings.SUPABASE_URL or not settings.SUPABASE_PUBLISHABLE_KEY:
            return "not configured"
        origin = trusted_https_origin(settings.SUPABASE_URL)
        return await checked(await client.get(origin + "/auth/v1/settings",
                                    headers={"apikey": settings.SUPABASE_PUBLISHABLE_KEY}))
    if name == "gemini":
        if not settings.GEMINI_API_KEY:
            return "not configured"
        model = settings.GEMINI_MODEL.removeprefix("models/")
        if not re.fullmatch(r"[a-zA-Z0-9._-]+", model):
            raise ValueError("Invalid model")
        response = await client.get("https://generativelanguage.googleapis.com/v1beta/models/" + model,
                                    headers={"x-goog-api-key": settings.GEMINI_API_KEY})
        return await checked(response)
    if name == "razorpay":
        if not settings.RAZORPAY_KEY_ID or not settings.RAZORPAY_KEY_SECRET:
            return "not configured"
        # Only a GET with a synthetic receipt; no order creation, capture, refund or PII.
        response = await client.get("https://api.razorpay.com/v1/orders",
                                    params={"count": 1, "receipt": "rr-readonly-connectivity-check"},
                                    auth=(settings.RAZORPAY_KEY_ID, settings.RAZORPAY_KEY_SECRET))
        mode = "live" if settings.RAZORPAY_KEY_ID.startswith("rzp_live_") else "test/unknown"
        return f"{await checked(response)}; {mode} credentials; no payment attempted"
    if name == "firebase":
        if not settings.FCM_ENABLED or not (settings.FIREBASE_SERVICE_ACCOUNT_JSON or settings.GOOGLE_APPLICATION_CREDENTIALS):
            return "not configured"
        account = service_account()
        project = account["project_id"]
        if not re.fullmatch(r"[a-z0-9-]{6,63}", project):
            raise ValueError("Invalid project")
        token = await access_token(client, account)
        # FCM validate_only explicitly prevents delivery; no device token is requested.
        response = await client.post(f"https://fcm.googleapis.com/v1/projects/{project}/messages:send",
            headers={"Authorization": f"Bearer {token}"},
            json={"validate_only": True, "message": {"topic": "rr-credential-validation",
                                                      "notification": {"title": "Validation only", "body": "No delivery"}}})
        return await checked(response)
    raise ValueError("Unsupported probe")


async def bounded_probe(name, client):
    try:
        async with asyncio.timeout(15):
            return await probe(name, client)
    except httpx.HTTPStatusError as exc:
        return f"failed (HTTP {exc.response.status_code})"
    except Exception as exc:
        return f"failed ({type(exc).__name__})"


async def main(names):
    try:
        async with httpx.AsyncClient(verify=ssl.create_default_context(cafile=certifi.where()),
                                     timeout=6, trust_env=False, follow_redirects=False) as client:
            outcomes = await asyncio.gather(*(bounded_probe(name, client) for name in names))
        for name, result in zip(names, outcomes):
            print(name, ":", result)
        return 0 if all(result.startswith("ok") for result in outcomes) else 1
    finally:
        await engine.dispose()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live-readonly", action="store_true", required=True,
                        help="Confirm bounded external requests against your configured accounts.")
    parser.add_argument("--check", choices=NAMES, action="append")
    args = parser.parse_args()
    raise SystemExit(asyncio.run(main(args.check or NAMES)))
