"""Atomic shared rate limits, including across Lambda workers."""
import hashlib
import hmac
import time
from fastapi import HTTPException
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.config import settings
from app.models.auth_attempt import AuthAttempt

WINDOW_SECONDS = 600
async def rate_limit(db, scope: str, identifier: str, limit: int):
    key = hmac.new(settings.JWT_SECRET_KEY.encode(), f"{scope}:{identifier}".encode(), hashlib.sha256).hexdigest()
    window = int(time.time()) // WINDOW_SECONDS
    table = AuthAttempt.__table__
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    # A single atomic upsert; no read/write race across workers.
    stmt = insert(table).values(key=key, window=window, attempts=1)
    stmt = stmt.on_conflict_do_update(index_elements=[table.c.key], set_={
        "window": case((table.c.window > window, table.c.window), else_=window),
        "attempts": case((table.c.window >= window, case((table.c.attempts >= limit + 1, table.c.attempts), else_=table.c.attempts + 1)), else_=1),
    }).returning(table.c.attempts)
    count = (await db.execute(stmt)).scalar_one()
    # Bound retention; no raw email, phone, token or IP is stored.
    await db.execute(delete(table).where(table.c.window < window - 144))
    await db.commit()
    if count > limit:
        raise HTTPException(429, "Too many requests. Try again later.",
                            headers={"Retry-After": str(WINDOW_SECONDS - int(time.time()) % WINDOW_SECONDS)})
