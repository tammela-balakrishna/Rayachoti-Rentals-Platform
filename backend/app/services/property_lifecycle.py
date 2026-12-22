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


def record_lifecycle(db, prop, actor, event_type, owner_active=True):
    from app.services.property_service import availability_state, aware
    now=utc_now()
    until=None
    if owner_active and availability_state(prop,now)=="available_now":
        until=min(aware(t) for t in (prop.availability_expires_at,prop.plan_expires_at) if t is not None)
    db.add(PropertyLifecycleEvent(property_id=prop.id, actor_id=actor.id if actor else None,
        event_type=event_type, rental_status=prop.rental_status, upcoming=bool(prop.availability_upcoming),
        active=prop.is_active, rent_amount=prop.rent_amount, available_from=prop.available_from,
        confirmed_at=prop.availability_confirmed_at, verified=prop.is_verified,
        created_at=now, market_observed=True, market_until=until))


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
        Property.availability_expires_at <= threshold,
        or_(Property.availability_upcoming.is_(False), Property.available_from.is_(None), Property.available_from > today),
        ~select(Notification.id).where(Notification.user_id == Property.owner_id,
            Notification.event_key == key).exists()
    ).order_by(Property.availability_expires_at, Property.id).limit(100))).all()
    for prop, event_key in rows:
        await notify(db, [prop.owner_id], event_key, "availability_reminder", "/dashboard")
    # A forecast arriving is a separate reason to remind the owner. Do not
    # suppress it just because the earlier confirmation deadline was notified.
    move_in_key = literal("upcoming-due:") + cast(Property.id, String) + literal(":") + cast(Property.available_from, String)
    due = (await db.execute(select(Property, move_in_key).where(
        Property.is_active.is_(True), Property.rental_status == "available",
        Property.owner.has(User.is_active.is_(True)), Property.availability_upcoming.is_(True),
        Property.available_from.is_not(None), Property.available_from <= today,
        ~select(Notification.id).where(Notification.user_id == Property.owner_id,
            Notification.event_key == move_in_key).exists()
    ).order_by(Property.available_from, Property.id).limit(100-len(rows)))).all()
    for prop, event_key in due:
        await notify(db, [prop.owner_id], event_key, "availability_reminder", "/dashboard")
    return len(rows) + len(due)


async def dispatch_availability_reminders():
    async with AsyncSessionLocal() as db:
        count = await availability_reminders(db, utc_now())
        from app.services.rental_operations import generate_monthly_invoices, rental_reminders
        count += await generate_monthly_invoices(db, utc_now())
        count += await rental_reminders(db, utc_now())
        await db.commit()
        return count


async def observed_market_days(db,property_id):
    """Lower-bound observation from real post-migration availability snapshots."""
    from app.services.property_service import aware
    events=(await db.scalars(select(PropertyLifecycleEvent).where(
        PropertyLifecycleEvent.property_id==property_id,PropertyLifecycleEvent.market_observed.is_(True))
        .order_by(PropertyLifecycleEvent.created_at,PropertyLifecycleEvent.id).limit(10001))).all()
    truncated=len(events)>10000
    events=events[:10001]
    total=0.0;now=utc_now();periods=[]
    for i,event in enumerate(events[:10000]):
        if event.market_until is None:continue
        start=aware(event.created_at)
        end=min(now,aware(event.market_until),aware(events[i+1].created_at) if i+1<len(events) else now)
        if end>start:
            total+=(end-start).total_seconds()
            if periods and start<=periods[-1]["end"]:
                periods[-1]["end"]=max(periods[-1]["end"],end)
            else:periods.append({"start":start,"end":end})
    return {"observed_days":round(total/86400,2) if events else None,
            "observed_since":events[0].created_at if events else None,"observation_truncated":truncated,"observed_period_count":len(periods),"observed_periods":periods[-30:]}

