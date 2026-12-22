"""Readiness checks and bounded, privacy-safe scheduler status."""
import asyncio
from datetime import datetime, timedelta, timezone
from time import perf_counter
from sqlalchemy import select, text, case
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import engine, AsyncSessionLocal
from app.models.base import utc_now
from app.models.operations import ScheduledJobHealth

EXPECTED_REVISION = "20261222_0021"
JOB_NAMES = ("reminders", "digests", "push")


def aware(value: datetime) -> datetime:
    return value if value.tzinfo is not None else value.replace(tzinfo=timezone.utc)


async def check_release_schema() -> bool:
    """Read-only exact Alembic head check; do not expose revision on a public route."""
    async with asyncio.timeout(5):
        async with engine.connect() as conn:
            revisions = (await conn.execute(text("SELECT version_num FROM alembic_version"))).scalars().all()
    return revisions == [EXPECTED_REVISION]


async def store_job_result(db: AsyncSession, job: str, status: str, at: datetime, duration_ms: int):
    if job not in JOB_NAMES or status not in ("success", "failed", "disabled"):
        raise ValueError("Unknown scheduler result")
    factory = pg_insert if db.bind.dialect.name == "postgresql" else sqlite_insert
    stmt = factory(ScheduledJobHealth).values(
        job=job, status=status, observed_at=at, duration_ms=max(0, duration_ms),
        last_success_at=at if status == "success" else None,
    )
    # Concurrent or reordered invocations cannot overwrite a newer heartbeat.
    table = ScheduledJobHealth.__table__
    stmt = stmt.on_conflict_do_update(
        index_elements=["job"],
        set_={
            "status": stmt.excluded.status,
            "observed_at": stmt.excluded.observed_at,
            "duration_ms": stmt.excluded.duration_ms,
            "last_success_at": case(
                (stmt.excluded.status == "success", stmt.excluded.observed_at),
                else_=table.c.last_success_at,
            ),
        },
        where=stmt.excluded.observed_at >= table.c.observed_at,
    )
    await db.execute(stmt)


async def persist_job_results(results: list[tuple[str, str, datetime, int]]) -> None:
    # One short transaction per scheduled invocation, not per web request.
    async with asyncio.timeout(4):
        async with AsyncSessionLocal() as db:
            for job, status, at, duration in results:
                await store_job_result(db, job, status, at, duration)
            await db.commit()


def job_status(job: str, row: ScheduledJobHealth | None, now: datetime) -> dict:
    enabled = job != "push" or settings.FCM_ENABLED
    threshold = timedelta(minutes=15 if job == "push" and settings.FCM_DEDICATED_SCHEDULE else 40)
    if not enabled:
        status = "disabled"
    elif row is None:
        status = "unknown"
    elif row.status == "failed":
        status = "failed"
    elif row.status == "disabled" or now - aware(row.observed_at) > threshold:
        status = "stale"
    else:
        status = "healthy"
    return {
        "job": job, "status": status,
        "observed_at": aware(row.observed_at) if row else None,
        "last_success_at": aware(row.last_success_at) if row and row.last_success_at else None,
        "duration_ms": row.duration_ms if row else None,
    }


def provider_configuration() -> dict[str, str]:
    flags = {
        "supabase": bool(settings.SUPABASE_URL and settings.SUPABASE_PUBLISHABLE_KEY),
        "gemini": bool(settings.GEMINI_API_KEY),
        "firebase": bool(settings.FCM_ENABLED and (settings.FIREBASE_SERVICE_ACCOUNT_JSON or settings.GOOGLE_APPLICATION_CREDENTIALS)),
        "razorpay": bool(settings.RAZORPAY_KEY_ID and settings.RAZORPAY_KEY_SECRET and settings.RAZORPAY_WEBHOOK_SECRET and not settings.ALLOW_MOCK_PAYMENTS),
        "cloudinary": bool(settings.CLOUDINARY_CLOUD_NAME and settings.CLOUDINARY_API_KEY and settings.CLOUDINARY_API_SECRET),
        "geoapify": bool(settings.GEOAPIFY_API_KEY),
    }
    return {name: "configured" if present else "not_configured" for name, present in flags.items()}


async def operations_snapshot(db: AsyncSession) -> dict:
    start = perf_counter()
    async with asyncio.timeout(5):
        await db.execute(text("SELECT 1"))
        latency = round((perf_counter() - start) * 1000)
        rows = (await db.scalars(select(ScheduledJobHealth))).all()
    by_name = {row.job: row for row in rows}
    now = utc_now()
    return {"checked_at": now, "database": {"status": "healthy", "query_ms": latency},
            "jobs": [job_status(job, by_name.get(job), now) for job in JOB_NAMES],
            "providers": provider_configuration()}

