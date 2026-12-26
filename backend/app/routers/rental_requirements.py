"""Role-scoped anonymous rental requests and matching listing responses."""
from datetime import date, datetime, timedelta, timezone
from typing import Literal
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.constants import RAYACHOTI_NEIGHBORHOODS
from app.database import get_db
from app.models.base import utc_now
from app.models.property import BHKType, Property
from app.models.rental_requirement import RentalRequirement as Requirement, RentalRequirementOffer as Offer
from app.models.user import User, UserRole
from app.routers.legal import require_current_consent
from app.services.property_service import aware, locality_aliases, public_conditions
from app.utils.deps import require_roles
from app.services.notification_service import notify

router = APIRouter(prefix="/rental-requirements", tags=["rental requirements"])
tenant_role = require_roles(UserRole.TENANT)
owner_role = require_roles(UserRole.LANDLORD)
MAX_ACTIVE = 5
PAGE_SIZE = 20
IST = timezone(timedelta(hours=5, minutes=30))


class RequirementCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    bhk_type: BHKType
    neighborhood_slug: str | None = None
    max_rent: int = Field(gt=0, le=10_000_000, strict=True)
    move_in_date: date | None = None
    share_with_owners: Literal[True]

    @field_validator("neighborhood_slug")
    @classmethod
    def known_locality(cls, value):
        if value is not None and value not in {a.slug for a in RAYACHOTI_NEIGHBORHOODS}:
            raise ValueError("Choose a Rayachoti locality or any area.")
        return value

    @field_validator("move_in_date")
    @classmethod
    def future_date(cls, value):
        today = datetime.now(IST).date()
        if value is not None and not today <= value <= today + timedelta(days=180):
            raise ValueError("Choose a move-in date within the next 180 days.")
        return value


class RequirementView(BaseModel):
    id: uuid.UUID
    bhk_type: BHKType
    neighborhood_slug: str | None
    max_rent: int
    move_in_date: date | None
    created_at: datetime
    expires_at: datetime
    status: Literal["open", "closed", "expired"]


class RequirementPage(BaseModel):
    items: list[RequirementView]
    has_more: bool


class OfferCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    property_id: uuid.UUID


class ListingMatch(BaseModel):
    property_id: uuid.UUID
    title: str
    slug: str
    rent_amount: int
    security_deposit: int | None
    neighborhood: str
    already_offered: bool
    offer_id: uuid.UUID | None = None
    offer_status: str | None = None


def view(req, now):
    return RequirementView(
        id=req.id, bhk_type=req.bhk_type, neighborhood_slug=req.neighborhood_slug,
        max_rent=req.max_rent, move_in_date=req.move_in_date, created_at=aware(req.created_at),
        expires_at=aware(req.expires_at),
        status="closed" if req.closed_at else "expired" if aware(req.expires_at) <= now else "open",
    )


def open_conditions(now):
    return [
        Requirement.closed_at.is_(None), Requirement.expires_at > now,
        select(User.id).where(User.id == Requirement.tenant_id,
                              User.is_active.is_(True), User.role == UserRole.TENANT).exists(),
    ]


def match_conditions(req, now):
    filters = [*public_conditions(now), Property.bhk_type == BHKType(req.bhk_type),
               Property.rent_amount <= req.max_rent]
    if req.move_in_date:
        from sqlalchemy import or_
        filters.append(or_(Property.available_from.is_(None), Property.available_from <= req.move_in_date))
    if req.neighborhood_slug:
        filters.append(func.lower(func.trim(Property.neighborhood)).in_(locality_aliases(req.neighborhood_slug)))
    return filters


def listing_view(prop, offered, offer=None):
    return ListingMatch(property_id=prop.id, title=prop.title, slug=prop.slug,
                        rent_amount=prop.rent_amount, security_deposit=prop.security_deposit,
                        neighborhood=prop.neighborhood, already_offered=offered, offer_id=offer.id if offer else None, offer_status=offer.status if offer else None)


async def own_requirement(db, rid, user, lock=False):
    stmt = select(Requirement).where(Requirement.id == rid, Requirement.tenant_id == user.id)
    req = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    if req is None:
        raise HTTPException(404, "Rental request not found.")
    return req


async def open_requirement(db, rid, now, lock=False):
    stmt = select(Requirement).where(Requirement.id == rid, *open_conditions(now))
    req = (await db.execute(stmt.with_for_update() if lock else stmt)).scalar_one_or_none()
    if req is None:
        raise HTTPException(404, "Rental request is no longer available.")
    return req


async def page(db, stmt, offset, now):
    rows = (await db.execute(stmt.order_by(Requirement.created_at.desc(), Requirement.id)
                            .offset(offset).limit(PAGE_SIZE + 1))).scalars().all()
    return RequirementPage(items=[view(r, now) for r in rows[:PAGE_SIZE]], has_more=len(rows) > PAGE_SIZE)


@router.post("", response_model=RequirementView, status_code=201, dependencies=[Depends(require_current_consent)])
async def create_request(payload: RequirementCreate, user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    now = utc_now()
    # Serialize concurrent submissions for the same tenant in PostgreSQL.
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    count = (await db.execute(select(func.count(Requirement.id)).where(
        Requirement.tenant_id == user.id, Requirement.closed_at.is_(None), Requirement.expires_at > now
    ))).scalar_one()
    if count >= MAX_ACTIVE:
        raise HTTPException(409, "Close an existing request before creating another (maximum five open requests).")
    req = Requirement(tenant_id=user.id, bhk_type=payload.bhk_type.value,
                      neighborhood_slug=payload.neighborhood_slug, max_rent=payload.max_rent,
                      move_in_date=payload.move_in_date, expires_at=now + timedelta(days=30))
    db.add(req)
    await db.flush()
    owners = (await db.scalars(select(Property.owner_id).join(User, User.id == Property.owner_id).where(
        User.role == UserRole.LANDLORD, *match_conditions(req, now)
    ).distinct())).all()
    await notify(db, owners, f"requirement:{req.id}", "rental_request", "/requirements")
    await db.commit()
    return view(req, now)


@router.get("/mine", response_model=RequirementPage)
async def my_requests(offset: int = Query(0, ge=0, le=10000), user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    return await page(db, select(Requirement).where(Requirement.tenant_id == user.id), offset, utc_now())


@router.get("/open", response_model=RequirementPage)
async def open_requests(offset: int = Query(0, ge=0, le=10000), user: User = Depends(owner_role), db: AsyncSession = Depends(get_db)):
    now = utc_now()
    return await page(db, select(Requirement).where(*open_conditions(now)), offset, now)


@router.post("/{rid}/close", response_model=RequirementView)
async def close_request(rid: uuid.UUID, user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    req = await own_requirement(db, rid, user, lock=True)
    now = utc_now()
    if not req.closed_at and aware(req.expires_at) > now:
        req.closed_at = now
    await db.commit()
    return view(req, now)


@router.get("/{rid}/eligible-properties", response_model=list[ListingMatch])
async def eligible_properties(rid: uuid.UUID, user: User = Depends(owner_role), db: AsyncSession = Depends(get_db)):
    now = utc_now()
    req = await open_requirement(db, rid, now)
    offered = select(Offer.id).where(Offer.requirement_id == rid, Offer.property_id == Property.id).exists()
    rows = (await db.execute(select(Property, offered.label("offered")).where(
        Property.owner_id == user.id, *match_conditions(req, now)
    ).order_by(offered, Property.created_at.desc()).limit(100))).all()
    offers = {o.property_id: o for o in (await db.scalars(select(Offer).where(Offer.requirement_id == rid, Offer.property_id.in_([p.id for p, _ in rows])))).all()}
    return [listing_view(prop, sent, offers.get(prop.id)) for prop, sent in rows]


@router.post("/{rid}/offers", response_model=ListingMatch, dependencies=[Depends(require_current_consent)])
async def send_offer(rid: uuid.UUID, payload: OfferCreate, user: User = Depends(owner_role), db: AsyncSession = Depends(get_db)):
    now = utc_now()
    req = await open_requirement(db, rid, now, lock=True)
    # Locking the request serializes offer creation and closure, including retries.
    prop = (await db.execute(select(Property).where(
        Property.id == payload.property_id, Property.owner_id == user.id,
        *match_conditions(req, now)
    ).with_for_update())).scalar_one_or_none()
    if prop is None:
        raise HTTPException(404, "Choose one of your available listings matching this request.")
    exists = (await db.execute(select(Offer.id).where(Offer.requirement_id == rid, Offer.property_id == prop.id))).scalar_one_or_none()
    if exists is None:
        db.add(Offer(requirement_id=rid, property_id=prop.id))
        await notify(db, [req.tenant_id], f"offer:{rid}:{prop.id}", "rental_offer", "/requirements")
    await db.commit()
    offer = await db.scalar(select(Offer).where(Offer.requirement_id == rid, Offer.property_id == prop.id))
    return listing_view(prop, True, offer)


@router.get("/{rid}/offers", response_model=list[ListingMatch])
async def my_offers(rid: uuid.UUID, user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    req = await own_requirement(db, rid, user)
    rows = (await db.execute(select(Property, Offer).join(Offer, Offer.property_id == Property.id).where(
        Offer.requirement_id == rid, *match_conditions(req, utc_now())
    ).order_by(Offer.created_at.desc()).limit(100))).all()
    return [listing_view(prop, True, offer) for prop, offer in rows]



class OfferResponse(BaseModel):
    model_config = ConfigDict(extra="forbid")
    status: Literal["accepted", "declined", "withdrawn"]
    note: str | None = Field(None, max_length=500)


@router.patch("/offers/{oid}/response", dependencies=[Depends(require_current_consent)])
async def respond_offer(oid: uuid.UUID, data: OfferResponse, user: User = Depends(require_roles(UserRole.TENANT, UserRole.LANDLORD)), db: AsyncSession = Depends(get_db)):
    offer = await db.scalar(select(Offer).where(Offer.id == oid))
    if not offer:
        raise HTTPException(404, "Offer not found.")
    req = await db.scalar(select(Requirement).where(Requirement.id == offer.requirement_id).with_for_update())
    prop = await db.scalar(select(Property).where(Property.id == offer.property_id).with_for_update())
    offer = await db.scalar(select(Offer).where(Offer.id == oid).with_for_update().execution_options(populate_existing=True))
    if (user.role == UserRole.TENANT and (req.tenant_id != user.id or data.status == "withdrawn")) or (user.role == UserRole.LANDLORD and (prop.owner_id != user.id or data.status != "withdrawn")):
        raise HTTPException(404, "Offer not found.")
    if offer.status == data.status:
        return {"id": offer.id, "status": offer.status}
    if offer.status != "pending" or req.closed_at or aware(req.expires_at) <= utc_now():
        raise HTTPException(409, "Offer is no longer pending.")
    if data.status == "accepted" and not await db.scalar(select(Property.id).where(Property.id == prop.id, *match_conditions(req, utc_now()))):
        raise HTTPException(409, "Property no longer matches this request.")
    offer.status = data.status
    offer.response_note = data.note
    offer.responded_at = utc_now()
    other = prop.owner_id if user.role == UserRole.TENANT else req.tenant_id
    await notify(db, [other], f"offer-response:{offer.id}", "rental_offer_response", "/requirements")
    if data.status == "accepted":
        from app.services.rental_operations import ensure_lead
        await ensure_lead(db, prop.id, req.tenant_id)
    await db.commit()
    return {"id": offer.id, "status": offer.status}
