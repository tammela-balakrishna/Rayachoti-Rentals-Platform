"""Append transaction-local snapshots; never backdate historical evidence."""
from datetime import timedelta
from sqlalchemy import select, or_
from app.config import settings
from app.database import AsyncSessionLocal
from app.models.base import utc_now
from app.models.property import Property
from app.models.property_lifecycle import PropertyLifecycleEvent
from app.models.user import User
from app.models.notification import Notification
from app.services.notification_service import notify


def record_lifecycle(db, prop, actor, event_type):
    db.add(PropertyLifecycleEvent(property_id=prop.id, actor_id=actor.id if actor else None,
        event_type=event_type, rental_status=prop.rental_status, upcoming=bool(prop.availability_upcoming),
        active=prop.is_active, rent_amount=prop.rent_amount, available_from=prop.available_from,
        confirmed_at=prop.availability_confirmed_at, verified=prop.is_verified))


async def availability_reminders(db, now):
    """Send at most one reminder per confirmation window or upcoming move-in date."""
    today = (now + timedelta(hours=5, minutes=30)).date()
    threshold = now + timedelta(days=settings.AVAILABILITY_REMINDER_DAYS)
    # Use a stable deadline key, not scan time. Exclude already recorded reminders
    # so a large batch of older reminders cannot starve the rest of the queue.
    from sqlalchemy import String, cast, literal
    deadline = cast(Property.availability_expires_at, String)
    # A new cycle/confirmation produces a different event key.
    key = literal("availability:") + cast(Property.id, String) + literal(":") + deadline
    rows = (await db.execute(select(Property, key).where(
        Property.is_active.is_(True), Property.rental_status == "available",
        Property.owner.has(User.is_active.is_(True)), Property.availability_expires_at.is_not(None),
        or_(Property.availability_expires_at <= threshold,
            Property.availability_upcoming.is_(True) & (Property.available_from <= today)),
        ~select(Notification.id).where(Notification.user_id == Property.owner_id,
            Notification.event_key == key).exists()
    ).order_by(Property.availability_expires_at, Property.id).limit(100))).all()
    for prop, event_key in rows:
        await notify(db, [prop.owner_id], event_key, "availability_reminder", "/dashboard")
    return len(rows)


async def dispatch_availability_reminders():
    async with AsyncSessionLocal() as db:
        count = await availability_reminders(db, utc_now())
        await db.commit()
        return count
