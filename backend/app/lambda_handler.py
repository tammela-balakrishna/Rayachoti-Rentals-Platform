import asyncio
import logging
from time import perf_counter
from mangum import Mangum

from app.main import app
from app.config import settings
from app.models.base import utc_now
from app.services.operations import persist_job_results
from app.services.push_service import dispatch_push
from app.services.property_lifecycle import dispatch_availability_reminders


from app.services.market_automation import dispatch_digests

logger = logging.getLogger("rayachoti_rentals.scheduler")


async def scheduled(event=None):
    # Preserve the maintenance-only deployment unless separate push has been enabled.
    names = {arn.rsplit("/", 1)[-1] for arn in (event or {}).get("resources", [])
             if isinstance(arn, str)}
    jobs = [("push", dispatch_push)] if names == {"rayachoti-push-dispatch"} else [
        ("reminders", dispatch_availability_reminders), ("digests", dispatch_digests)]
    if names != {"rayachoti-push-dispatch"} and not settings.FCM_DEDICATED_SCHEDULE:
        jobs.append(("push", dispatch_push))
    result = {}
    failed = []
    observations = []
    for name, job in jobs:
        started = perf_counter()
        try:
            value = await job()
            if isinstance(value, dict) and value.get("retry"):
                raise RuntimeError("Retryable job failure")
            result[name] = value
            status = "disabled" if isinstance(value, dict) and value.get("enabled") is False else "success"
            elapsed = round((perf_counter()-started)*1000)
            observations.append((name, status, utc_now(), elapsed))
            logger.info("scheduled_job=%s status=%s duration_ms=%d", name, status, elapsed)
        except Exception as exc:
            failed.append(name)
            observations.append((name, "failed", utc_now(), round((perf_counter()-started)*1000)))
            logger.error("scheduled_job=%s status=failed error_type=%s duration_ms=%.1f",
                         name, type(exc).__name__, (perf_counter()-started)*1000)
    if settings.ENVIRONMENT in ("production", "staging"):
        try:
            await persist_job_results(observations)
        except Exception as exc:
            # A database outage is still visible to CloudWatch even if writing a heartbeat fails.
            logger.error("scheduled_monitor=failed error_type=%s", type(exc).__name__)
            failed.append("monitor")
    if failed:
        # Allow asynchronous Lambda retry; previously completed jobs are guarded by
        # database deduplication/row locks. Push delivery remains at-least-once.
        raise RuntimeError("Scheduled jobs failed: " + ", ".join(failed))
    return result


http_handler = Mangum(app, lifespan="off")


def handler(event, context):
    # This is a top-level EventBridge invocation, not an HTTP endpoint.
    if event.get("source") == "aws.events" and event.get("detail-type") == "Scheduled Event":
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop.run_until_complete(scheduled(event))
    return http_handler(event, context)
