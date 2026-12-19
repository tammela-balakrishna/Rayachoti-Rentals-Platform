"""Closing a listing or time slot cancels future appointments in the same transaction."""
from sqlalchemy import select, update
from app.models.property_visit import PropertyVisitBooking, PropertyVisitSlot


async def close_future_visits(db, now, *, property_id=None, slot_id=None):
    filters = [PropertyVisitSlot.starts_at > now]
    if property_id is not None:
        filters.append(PropertyVisitSlot.property_id == property_id)
    elif slot_id is not None:
        filters.append(PropertyVisitSlot.id == slot_id)
    else:
        raise ValueError("A property or slot is required.")
    ids = select(PropertyVisitSlot.id).where(*filters)
    await db.execute(update(PropertyVisitBooking).where(
        PropertyVisitBooking.slot_id.in_(ids),
        PropertyVisitBooking.status.in_(("pending", "confirmed")),
    ).values(status="cancelled", updated_at=now))
    await db.execute(update(PropertyVisitSlot).where(*filters).values(is_open=False, updated_at=now).execution_options(synchronize_session="fetch"))
