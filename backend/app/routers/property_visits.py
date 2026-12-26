"""Private visit requests, with a public view of unreserved owner-published slots."""
from datetime import datetime, timedelta, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, AwareDatetime
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.base import utc_now
from app.models.property import Property
from app.models.property_visit import PropertyVisitSlot as Slot, PropertyVisitBooking as Booking
from app.models.user import User, UserRole
from app.routers.legal import require_current_consent
from app.services.property_service import aware, discoverable_conditions
from app.services.visit_lifecycle import close_future_visits
from app.services.notification_service import notify
from app.utils.deps import require_roles

router = APIRouter(prefix="/property-visits", tags=["Property visits"])
tenant = require_roles(UserRole.TENANT)
landlord = require_roles(UserRole.LANDLORD, UserRole.ADMIN)
participant = require_roles(UserRole.TENANT, UserRole.LANDLORD, UserRole.ADMIN)
active = ("pending", "confirmed")
IST = timezone(timedelta(hours=5, minutes=30))
DURATION = timedelta(minutes=30)


class SlotInput(BaseModel):
    starts_at: AwareDatetime


class BookingInput(BaseModel):
    slot_id: uuid.UUID


class ActionInput(BaseModel):
    action: Literal["confirm", "reject", "cancel", "complete", "no_show"]


def private(response):
    response.headers["Cache-Control"] = "private, no-store"


def slot_out(slot, *, reserved=False):
    return dict(id=slot.id, property_id=slot.property_id, starts_at=aware(slot.starts_at),
                is_open=slot.is_open, reserved=reserved)


async def visible(db, prop_id, now):
    return (await db.scalar(select(Property.id).where(Property.id == prop_id, *discoverable_conditions(now)))) is not None


def within_window(prop, start):
    # Legacy unconfirmed listings must be reconfirmed before accepting visits.
    return bool(prop.availability_expires_at and start + DURATION <= aware(prop.availability_expires_at)
                and (not prop.plan_expires_at or start + DURATION <= aware(prop.plan_expires_at)))


async def lock_property(db, pid):
    prop = await db.scalar(select(Property).where(Property.id == pid).with_for_update())
    if not prop:
        raise HTTPException(404, "Property not found.")
    return prop


async def lock_slot(db, sid):
    pid = await db.scalar(select(Slot.property_id).where(Slot.id == sid))
    if not pid:
        raise HTTPException(404, "Slot not found.")
    prop = await lock_property(db, pid)
    slot = await db.scalar(select(Slot).where(Slot.id == sid).with_for_update())
    return prop, slot


def booking_out(b, slot, prop, *, owner=False, public=True, name=None):
    now = utc_now()
    effective = b.status
    if b.status == "pending" and aware(slot.starts_at) <= now:
        effective = "expired"
    elif b.status in active and aware(slot.starts_at) > now and (not public or not slot.is_open):
        effective = "unavailable"
    return dict(id=b.id, slot_id=slot.id, property_id=prop.id,
                title=prop.title if owner or public else None,
                slug=prop.slug if public else None,
                starts_at=aware(slot.starts_at), status=effective, stored_status=b.status,
                tenant_name=name if owner else None, ended=aware(slot.starts_at)+DURATION <= now)


@router.get("/properties/{pid}/slots")
async def public_slots(pid: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)):
    private(response)
    now = utc_now()
    if not await visible(db, pid, now):
        return []
    prop = await db.get(Property, pid)
    rows = (await db.scalars(select(Slot).where(
        Slot.property_id == pid, Slot.is_open.is_(True), Slot.starts_at > now,
        ~Slot.id.in_(select(Booking.slot_id).where(Booking.status.in_(active)))
    ).order_by(Slot.starts_at).limit(30))).all()
    return [slot_out(s) for s in rows if within_window(prop, aware(s.starts_at))]


@router.post("/properties/{pid}/slots", status_code=201, dependencies=[Depends(require_current_consent)])
async def create_slot(pid: uuid.UUID, payload: SlotInput, response: Response,
                      user: User = Depends(landlord), db: AsyncSession = Depends(get_db)):
    private(response)
    prop = await lock_property(db, pid)
    if prop.owner_id != user.id:
        raise HTTPException(403, "Only the listing owner can offer visits.")
    now = utc_now()
    start = payload.starts_at.astimezone(timezone.utc)
    local = start.astimezone(IST)
    if not now < start <= now + timedelta(days=30) or not 9 <= local.hour < 18 or local.minute not in (0, 30) or local.second or local.microsecond:
        raise HTTPException(422, "Choose a future 30-minute slot between 9 AM and 6 PM IST, within 30 days.")
    if not await visible(db, pid, now) or not within_window(prop, start):
        raise HTTPException(409, "Confirm listing availability before offering this visit time.")
    prior = await db.scalar(select(Slot).where(Slot.owner_id == user.id, Slot.starts_at == start))
    if prior and prior.property_id != pid:
        raise HTTPException(409, "You already have a slot at this time for another property.")
    if prior and prior.is_open:
        return slot_out(prior, reserved=bool(await db.scalar(select(Booking.id).where(Booking.slot_id == prior.id, Booking.status.in_(active)))))
    count = await db.scalar(select(func.count()).select_from(Slot).where(Slot.property_id == pid, Slot.is_open.is_(True), Slot.starts_at > now))
    if count >= 30:
        raise HTTPException(409, "Close a slot before offering more than 30 upcoming slots.")
    slot = prior or Slot(property_id=pid, owner_id=user.id, starts_at=start)
    slot.is_open = True
    db.add(slot)
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "This time is already offered.")
    return slot_out(slot)


@router.get("/slots")
async def owner_slots(response: Response, user: User = Depends(landlord), db: AsyncSession = Depends(get_db)):
    private(response)
    result = await db.execute(select(Slot, Booking.id).outerjoin(
        Booking, (Booking.slot_id == Slot.id) & Booking.status.in_(active)
    ).where(Slot.owner_id == user.id, Slot.starts_at > utc_now(), Slot.is_open.is_(True)).order_by(Slot.starts_at).limit(100))
    return [slot_out(s, reserved=bid is not None) for s, bid in result]


@router.post("/slots/{sid}/close")
async def close_slot(sid: uuid.UUID, response: Response, user: User = Depends(landlord), db: AsyncSession = Depends(get_db)):
    private(response)
    prop, slot = await lock_slot(db, sid)
    if prop.owner_id != user.id:
        raise HTTPException(403, "Not your slot.")
    if aware(slot.starts_at) <= utc_now():
        raise HTTPException(409, "This time has passed.")
    await close_future_visits(db, utc_now(), slot_id=sid)
    await db.commit()
    return {"closed": True}


@router.post("/bookings", status_code=201, dependencies=[Depends(require_current_consent)])
async def request_visit(payload: BookingInput, response: Response, user: User = Depends(tenant), db: AsyncSession = Depends(get_db)):
    private(response)
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    prop, slot = await lock_slot(db, payload.slot_id)
    now = utc_now()
    if not slot.is_open or aware(slot.starts_at) <= now or not within_window(prop, aware(slot.starts_at)) or not await visible(db, prop.id, now):
        raise HTTPException(409, "This visit time is no longer available.")
    existing = await db.scalar(select(Booking).where(Booking.slot_id == slot.id, Booking.status.in_(active)))
    if existing:
        if existing.tenant_id == user.id:
            return booking_out(existing, slot, prop)
        raise HTTPException(409, "Someone else has requested this slot.")
    future = [Booking.tenant_id == user.id, Booking.status.in_(active), Slot.starts_at > now]
    conflict = await db.scalar(select(Booking.id).join(Slot, Slot.id == Booking.slot_id).where(
        *future, (Slot.starts_at == slot.starts_at) | (Slot.property_id == prop.id)).limit(1))
    if conflict:
        raise HTTPException(409, "Cancel your existing visit for this property or time first.")
    count = await db.scalar(select(func.count()).select_from(Booking).join(Slot, Slot.id == Booking.slot_id).where(*future))
    if count >= 10:
        raise HTTPException(409, "You can have up to 10 upcoming visits.")
    booking = Booking(slot_id=slot.id, tenant_id=user.id, status="pending")
    db.add(booking)
    try:
        await db.flush()
        await notify(db, [prop.owner_id], f"visit:{booking.id}:requested", "visit_requested", "/visits")
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "This time was just booked.")
    return booking_out(booking, slot, prop)


@router.get("/bookings")
async def my_bookings(response: Response, offset: int = Query(0, ge=0, le=10000),
                      user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    owner = user.role in {UserRole.LANDLORD, UserRole.ADMIN}
    stmt = select(Booking, Slot, Property, User.name).join(Slot, Slot.id == Booking.slot_id).join(
        Property, Property.id == Slot.property_id).join(User, User.id == Booking.tenant_id)
    stmt = stmt.where(Property.owner_id == user.id if owner else Booking.tenant_id == user.id)
    rows = (await db.execute(stmt.order_by(Booking.created_at.desc(), Booking.id).offset(offset).limit(21))).all()
    now = utc_now()
    ids = [p.id for _, _, p, _ in rows]
    publics = set((await db.scalars(select(Property.id).where(Property.id.in_(ids), *discoverable_conditions(now)))).all())
    return {"items": [booking_out(b, s, p, owner=owner, public=p.id in publics and within_window(p, aware(s.starts_at)), name=n)
                       for b,s,p,n in rows[:20]], "has_more": len(rows)>20}


@router.patch("/bookings/{bid}", dependencies=[Depends(require_current_consent)])
async def change_booking(bid: uuid.UUID, payload: ActionInput, response: Response,
                         user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    sid = await db.scalar(select(Booking.slot_id).where(Booking.id == bid))
    if not sid:
        raise HTTPException(404, "Visit not found.")
    prop, slot = await lock_slot(db, sid)
    b = await db.scalar(select(Booking).where(Booking.id == bid).with_for_update())
    owner = user.role in {UserRole.LANDLORD, UserRole.ADMIN} and prop.owner_id == user.id
    if not owner and not (user.role == UserRole.TENANT and b.tenant_id == user.id):
        raise HTTPException(404, "Visit not found.")
    now = utc_now()
    future = aware(slot.starts_at) > now
    public = await visible(db, prop.id, now) and within_window(prop, aware(slot.starts_at))
    action = payload.action
    if action == "cancel" and b.status in active and future:
        b.status = "cancelled"
    elif owner and action == "reject" and b.status == "pending" and future:
        b.status = "rejected"
    elif owner and action == "confirm" and b.status == "pending" and future and public and slot.is_open and await db.scalar(select(User.is_active).where(User.id == b.tenant_id)):
        b.status = "confirmed"
    elif owner and action in ("complete", "no_show") and b.status == "confirmed" and aware(slot.starts_at) + DURATION <= now:
        b.status = "completed" if action == "complete" else "no_show"
    else:
        raise HTTPException(409, "This visit cannot be changed in that way.")
    await notify(db, [b.tenant_id if owner else prop.owner_id], f"visit:{bid}:{b.status}", "visit_" + b.status, "/visits")
    await db.commit()
    return booking_out(b, slot, prop, owner=owner, public=public)

