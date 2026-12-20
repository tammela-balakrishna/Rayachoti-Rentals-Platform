"""Tenant-only persistent shortlist and public, bounded comparison lookup."""
from datetime import datetime
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.models.base import utc_now
from app.models.property import Property
from app.models.saved_property import SavedProperty
from app.models.user import User, UserRole
from app.schemas.property import PropertySummary
from app.services.property_service import aware, discoverable_conditions, serialize_public_property
from app.utils.deps import require_roles

router = APIRouter(tags=["Saved properties and comparison"])
tenant_role = require_roles(UserRole.TENANT)
SAVED_LIMIT = 100
COMPARE_LIMIT = 3


class SavedItem(BaseModel):
    property_id: uuid.UUID
    saved_at: datetime
    property: PropertySummary | None


class SaveResult(BaseModel):
    property_id: uuid.UUID
    saved: bool


class ComparisonItem(BaseModel):
    property_id: uuid.UUID
    property: PropertySummary | None


def no_store(response: Response):
    response.headers["Cache-Control"] = "private, no-store"


async def public_properties(db, ids):
    if not ids:
        return {}
    props = (await db.execute(select(Property).options(selectinload(Property.owner)).where(
        Property.id.in_(ids), *discoverable_conditions(utc_now())
    ))).scalars().all()
    # Only public card data and the first eligible image are needed here.
    return {p.id: serialize_public_property(p).model_copy(update={"images": p.images[:1]}) for p in props}


@router.get("/saved-properties/ids", response_model=list[uuid.UUID])
async def saved_ids(response: Response, user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    no_store(response)
    return (await db.execute(select(SavedProperty.property_id).where(
        SavedProperty.tenant_id == user.id
    ).order_by(SavedProperty.created_at.desc(), SavedProperty.property_id))).scalars().all()


@router.get("/saved-properties", response_model=list[SavedItem])
async def list_saved(response: Response, user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    no_store(response)
    rows = (await db.execute(select(SavedProperty).where(
        SavedProperty.tenant_id == user.id
    ).order_by(SavedProperty.created_at.desc(), SavedProperty.property_id))).scalars().all()
    properties = await public_properties(db, [r.property_id for r in rows])
    # Keep an unavailable reference so the tenant can remove it; never include
    # hidden property data, even when the tenant previously saved the listing.
    return [SavedItem(property_id=r.property_id, saved_at=aware(r.created_at),
                      property=properties.get(r.property_id)) for r in rows]


@router.put("/saved-properties/{property_id}", response_model=SaveResult)
async def save_property(property_id: uuid.UUID, response: Response, user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    no_store(response)
    # Serialize all shortlist mutations for this account, including concurrent
    # requests from different devices. The composite PK prevents duplicates.
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    existing = await db.get(SavedProperty, (user.id, property_id))
    if existing is None:
        prop = (await db.execute(select(Property.id).where(
            Property.id == property_id, *discoverable_conditions(utc_now())
        ).with_for_update())).scalar_one_or_none()
        if prop is None:
            raise HTTPException(404, "Property is no longer available.")
        count = (await db.execute(select(func.count()).select_from(SavedProperty).where(
            SavedProperty.tenant_id == user.id
        ))).scalar_one()
        if count >= SAVED_LIMIT:
            raise HTTPException(409, "You can save up to 100 properties. Remove one to save another.")
        db.add(SavedProperty(tenant_id=user.id, property_id=property_id))
    await db.commit()
    return SaveResult(property_id=property_id, saved=True)


@router.delete("/saved-properties/{property_id}", response_model=SaveResult)
async def unsave_property(property_id: uuid.UUID, response: Response, user: User = Depends(tenant_role), db: AsyncSession = Depends(get_db)):
    no_store(response)
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    entry = await db.get(SavedProperty, (user.id, property_id))
    if entry is not None:
        await db.delete(entry)
    await db.commit()
    return SaveResult(property_id=property_id, saved=False)


@router.get("/property-comparison", response_model=list[ComparisonItem])
async def compare_properties(
    response: Response,
    property_id: list[uuid.UUID] = Query(min_length=1, max_length=COMPARE_LIMIT),
    db: AsyncSession = Depends(get_db),
):
    no_store(response)
    if len(set(property_id)) != len(property_id):
        raise HTTPException(422, "Choose distinct properties.")
    properties = await public_properties(db, property_id)
    # All viewers, including guests, receive only currently public listing data.
    return [ComparisonItem(property_id=pid, property=properties.get(pid)) for pid in property_id]
