"""Transactional notification creation. Delivery is independent of business mutations."""
import uuid
from sqlalchemy import select, or_
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from app.models.notification import ListingAlert, Notification
from app.models.user import User, UserRole
from app.constants import RAYACHOTI_NEIGHBORHOODS


async def notify(db, user_ids, event_key, kind, path):
    """Deduplicate per recipient/event even when two Lambda requests race."""
    ids = set(user_ids)
    if not ids:
        return
    table = Notification.__table__
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    for user_id in sorted(ids, key=str):
        await db.execute(insert(table).values(id=uuid.uuid4(), user_id=user_id,
            event_key=event_key, kind=kind, path=path).on_conflict_do_nothing(
                index_elements=[table.c.user_id, table.c.event_key]))


async def notify_listing(db, prop):
    # Import lazily to avoid property_service's dependency on this module.
    from app.services.property_service import locality_aliases
    slugs = [area.slug for area in RAYACHOTI_NEIGHBORHOODS
             if prop.neighborhood.strip().casefold() in locality_aliases(area.slug)]
    ids = (await db.scalars(select(ListingAlert.user_id).join(User, User.id == ListingAlert.user_id).where(
        ListingAlert.enabled.is_(True), User.is_active.is_(True), User.role == UserRole.TENANT,
        or_(ListingAlert.neighborhood_slug.is_(None), ListingAlert.neighborhood_slug.in_(slugs)),
        or_(ListingAlert.bhk_type.is_(None), ListingAlert.bhk_type == prop.bhk_type.value),
        or_(ListingAlert.max_rent.is_(None), ListingAlert.max_rent >= prop.rent_amount),
    ))).all()
    await notify(db, ids, f"listing:{prop.id}", "new_listing", f"/properties/{prop.slug}")
