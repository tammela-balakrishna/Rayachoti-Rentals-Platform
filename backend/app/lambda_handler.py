import asyncio
from mangum import Mangum

from app.main import app
from app.services.push_service import dispatch_push
from app.services.property_lifecycle import dispatch_availability_reminders


from app.services.market_automation import dispatch_digests

async def scheduled():
    reminders = await dispatch_availability_reminders()
    return {"reminders": reminders, "digests": await dispatch_digests(), "push": await dispatch_push()}

http_handler = Mangum(app, lifespan="off")


def handler(event, context):
    # This is a top-level EventBridge invocation, not an HTTP endpoint.
    if event.get("source") == "aws.events" and event.get("detail-type") == "Scheduled Event":
        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        return loop.run_until_complete(scheduled())
    return http_handler(event, context)
