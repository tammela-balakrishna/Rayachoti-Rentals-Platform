import asyncio
from mangum import Mangum

from app.main import app
from app.config import settings
from app.services.push_service import dispatch_push
from app.services.property_lifecycle import dispatch_availability_reminders


from app.services.market_automation import dispatch_digests

async def scheduled(event=None):
    # Preserve the original maintenance-only deployment unless a separate push
    # rule has been verified and explicitly enabled.
    names = {arn.rsplit("/", 1)[-1] for arn in (event or {}).get("resources", [])
             if isinstance(arn, str)}
    if names == {"rayachoti-push-dispatch"}:
        return {"push": await dispatch_push()}
    reminders = await dispatch_availability_reminders()
    result = {"reminders": reminders, "digests": await dispatch_digests()}
    if not settings.FCM_DEDICATED_SCHEDULE:
        result["push"] = await dispatch_push()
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
