"""Optional FCM HTTP v1 outbox delivery; run via scheduled Lambda, never client API."""
import asyncio
from datetime import timedelta
import json
import logging
from pathlib import Path
from urllib.parse import urlsplit

import httpx
import jwt
from sqlalchemy import delete, select, update

from app.config import settings
from app.database import AsyncSessionLocal
from app.models.base import utc_now
from app.models.notification import Notification, PushDevice, ListingAlert
from app.models.user import User
from app.models.property_lifecycle import PropertyInterest
import uuid

log = logging.getLogger(__name__)
TOKEN_URL = "https://oauth2.googleapis.com/token"


def service_account():
    if settings.FIREBASE_SERVICE_ACCOUNT_JSON:
        return json.loads(settings.FIREBASE_SERVICE_ACCOUNT_JSON)
    return json.loads(Path(settings.GOOGLE_APPLICATION_CREDENTIALS).read_text(encoding="utf-8"))


async def access_token(client, account):
    now = int(utc_now().timestamp())
    assertion = jwt.encode({"iss": account["client_email"], "scope": "https://www.googleapis.com/auth/firebase.messaging",
                            "aud": TOKEN_URL, "iat": now, "exp": now + 3600}, account["private_key"], algorithm="RS256")
    r = await client.post(TOKEN_URL, data={"grant_type":"urn:ietf:params:oauth:grant-type:jwt-bearer", "assertion":assertion})
    r.raise_for_status()
    return r.json()["access_token"]


async def send(client, access, project, token, notification, site):
    """Never send names, precise addresses, contact details or private booking content."""
    url = f"https://fcm.googleapis.com/v1/projects/{project}/messages:send"
    try:
        resp = await client.post(url, headers={"Authorization":f"Bearer {access}"}, json={"message":{
            "token":token, "notification":{"title":"Rayachoti Rentals", "body":"You have a new rental update. Open your notifications."},
            "webpush":{"headers":{"TTL":"3600"}, "notification":{"tag":str(notification.id)},
                       "fcm_options":{"link":site.rstrip("/")+"/notifications"}}
        }})
        if resp.is_success:
            return "ok"
        try:
            codes = [d.get("errorCode") for d in resp.json().get("error",{}).get("details",[]) if isinstance(d,dict)]
        except Exception:
            codes = []
        return "invalid" if "UNREGISTERED" in codes else "retry"
    except httpx.HTTPError:
        return "retry"


async def dispatch_push():
    if not settings.FCM_ENABLED or not (settings.FIREBASE_SERVICE_ACCOUNT_JSON or settings.GOOGLE_APPLICATION_CREDENTIALS):
        return {"enabled":False, "processed":0}
    try:
        account = service_account()
        project = account["project_id"]
        import re
        if not re.fullmatch(r"[a-z0-9-]{6,63}",project):
            raise ValueError("Invalid project")
        site = settings.FCM_SITE_URL
        parsed = urlsplit(site)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.path not in ("","/") or parsed.query or parsed.fragment:
            raise ValueError("Invalid site origin")
        now = utc_now()
        cutoff = now - timedelta(hours=24)
        async with httpx.AsyncClient(timeout=httpx.Timeout(5.0), follow_redirects=False, trust_env=False) as client:
            async with AsyncSessionLocal() as db:
                await db.execute(update(Notification).where(Notification.push_done.is_(False), Notification.created_at < cutoff).values(push_done=True))
                rows = (await db.scalars(select(Notification).join(User, User.id == Notification.user_id).where(
                    Notification.push_done.is_(False), Notification.created_at >= cutoff, User.is_active.is_(True),
                ).order_by(Notification.created_at).limit(10).with_for_update(of=Notification, skip_locked=True))).all()
                if not rows:
                    await db.commit()
                    return {"enabled":True,"processed":0}
                deliveries = []
                retry = set()
                for n in rows:
                    pref = await db.get(ListingAlert,n.user_id) if n.kind == "new_listing" else None
                    interest = None
                    if n.kind == "property_available":
                        try:
                            property_id = uuid.UUID(n.path.rsplit("/", 1)[-1])
                            interest = await db.get(PropertyInterest, (n.user_id, property_id))
                        except ValueError:
                            pass
                    if n.kind == "rental_digest":
                        from app.models.market_automation import DigestPreference
                        from app.services.market_automation import is_quiet
                        digest = await db.get(DigestPreference,n.user_id)
                        # Keep the in-app issue. Skip push outside the user's chosen window.
                        if not digest or not digest.enabled or is_quiet(digest,now):
                            n.push_done=True
                            continue
                    if n.read_at or (n.kind == "new_listing" and (not pref or not pref.enabled)) or (n.kind == "property_available" and not interest):
                        n.push_done=True
                        continue
                    devices = (await db.scalars(select(PushDevice.token).where(PushDevice.user_id == n.user_id,
                        PushDevice.created_at <= n.created_at).limit(5))).all()
                    if not devices:
                        n.push_done=True
                    else:
                        deliveries.append((n,devices))
                if deliveries:
                    async with asyncio.timeout(6):
                        access = await access_token(client, account)
                    jobs = [(n,t) for n,devices in deliveries for t in devices]
                    # Bound each wave; unfinished deliveries remain retryable.
                    gate = asyncio.Semaphore(10)
                    async def deliver(n, t):
                        async with gate:
                            return await send(client,access,project,t,n,site)
                    async with asyncio.timeout(12):
                        results = await asyncio.gather(*(deliver(n,t) for n,t in jobs))
                    for (n,t),result in zip(jobs,results):
                        if result == "invalid":
                            await db.execute(delete(PushDevice).where(PushDevice.token == t, PushDevice.user_id == n.user_id))
                        elif result == "retry":
                            retry.add(n.id)
                    for n,_ in deliveries:
                        n.push_attempts += 1
                        n.push_done = n.id not in retry or n.push_attempts >= 3
                await db.commit()
                return {"enabled":True, "processed":len(rows), "retry":bool(retry)}
    except Exception as exc:
        # Provider responses and credential paths may contain sensitive values.
        log.warning("FCM outbox delivery failed (%s)", type(exc).__name__)
        return {"enabled":True,"processed":0,"retry":True}


if __name__ == "__main__":
    print(asyncio.run(dispatch_push()))
