"""Property CRUD, optimized Rayachoti multi-filter search, and contact reveal routes."""

import uuid
from fastapi import Response
from sqlalchemy import select, func
from app.models.base import utc_now
from app.models.property import Property
from app.models.property_lifecycle import PropertyInterest, PropertyLifecycleEvent

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.routers.legal import require_current_consent
from app.constants import RAYACHOTI_NEIGHBORHOODS, SEARCH_AMENITIES
from app.database import get_db
from app.models.property import BHKType, FurnishingType, PlanTier, TargetTenant
from app.models.user import User, UserRole
from app.schemas.property import (
    ContactRevealRequest,
    ContactRevealResponse,
    NeighborhoodResponse,
    OwnerPropertyStatsResponse,
    PropertyCreate,
    PropertyDetailResponse,
    PublicPropertyDetailResponse,
    PropertyListResponse,
    PropertySortBy,
    PropertySummary,
    PropertyUpdate,
    RentalAvailabilityUpdate,
)
from app.services import property_service
from app.utils.deps import get_current_user, require_roles

router = APIRouter(prefix="/properties", tags=["Properties"])


def _parse_multi_str(values: list[str] | None) -> list[str] | None:
    """Support both repeated query params and comma-separated values."""
    if not values:
        return None
    parsed: list[str] = []
    for item in values:
        for part in item.split(","):
            cleaned = part.strip()
            if cleaned:
                parsed.append(cleaned)
    return parsed or None


def _parse_bhk_filters(values: list[str] | None) -> list[BHKType] | None:
    raw = _parse_multi_str(values)
    if not raw:
        return None
    try:
        return [BHKType(item) for item in raw]
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=f"Invalid bhk_type filter. Allowed values: {[e.value for e in BHKType]}",
        ) from exc


@router.get(
    "/neighborhoods",
    response_model=list[NeighborhoodResponse],
    summary="List curated Rayachoti neighborhoods with English & Telugu names",
)
async def list_neighborhoods() -> list[NeighborhoodResponse]:
    return [
        NeighborhoodResponse(
            slug=n.slug,
            name_en=n.name_en,
            name_te=n.name_te,
            zone=n.zone,
            popular_landmarks=list(n.popular_landmarks),
        )
        for n in RAYACHOTI_NEIGHBORHOODS
    ]


@router.get(
    "/me/listings",
    response_model=list[OwnerPropertyStatsResponse],
    summary="List properties owned by the authenticated landlord with lead counts",
)
async def list_my_properties(
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[OwnerPropertyStatsResponse]:
    return await property_service.list_owner_properties(current_user, db)


@router.get(
    "",
    response_model=PropertyListResponse,
    summary="Search active Rayachoti properties with multi-filter and plan-priority ranking",
)
async def search_properties(
    neighborhood: list[str] | None = Query(
        default=None,
        description="Filter by one or more Rayachoti neighborhoods (e.g., S.N. Colony, Masapeta)",
    ),
    bhk_type: list[str] | None = Query(
        default=None,
        description="Filter by rental type (repeat or comma-separate values)",
    ),
    target_tenant: TargetTenant | None = Query(default=None),
    furnishing: FurnishingType | None = Query(default=None),
    min_rent: int | None = Query(default=None, ge=0),
    max_rent: int | None = Query(default=None, ge=0),
    max_move_in: int | None = Query(default=None, ge=0),
    amenity: list[str] | None = Query(default=None, description="Require every selected amenity; repeat or comma-separate keys."),
    verified_only: bool = Query(default=False),
    plan_tier: PlanTier | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    sort_by: PropertySortBy = Query(default="recommended"),
    upcoming_days: int | None = Query(default=None, ge=7, le=60),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
) -> PropertyListResponse:
    if min_rent is not None and max_rent is not None and min_rent > max_rent:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_rent cannot be greater than max_rent.",
        )

    if upcoming_days is not None and upcoming_days not in (7, 15, 30, 60):
        raise HTTPException(422, "Choose an upcoming window of 7, 15, 30 or 60 days.")
    amenities = _parse_multi_str(amenity) or []
    if any(key not in SEARCH_AMENITIES for key in amenities):
        raise HTTPException(422, detail="Unknown amenity filter.")

    return await property_service.search_properties(
        db=db,
        neighborhoods=_parse_multi_str(neighborhood),
        bhk_types=_parse_bhk_filters(bhk_type),
        target_tenant=target_tenant,
        furnishing=furnishing,
        min_rent=min_rent,
        max_rent=max_rent,
        max_move_in=max_move_in,
        amenities=amenities,
        verified_only=verified_only,
        plan_tier=plan_tier,
        q=q,
        sort_by=sort_by,
        upcoming_days=upcoming_days,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=PropertyDetailResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_current_consent)],
    summary="Create a new Rayachoti property listing (landlord/admin)",
)
async def create_property(
    payload: PropertyCreate,
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PropertyDetailResponse:
    prop = await property_service.create_property(current_user, payload, db)
    return PropertyDetailResponse.model_validate(prop)


@router.get(
    "/{slug_or_id}",
    response_model=PublicPropertyDetailResponse,
    summary="Get public SSR-ready property details by UUID or SEO slug",
)
async def get_property(
    slug_or_id: str,
    track_view: bool = Query(default=True),
    db: AsyncSession = Depends(get_db),
) -> PublicPropertyDetailResponse:
    prop = await property_service.get_property_by_slug_or_id(
        slug_or_id, db, increment_views=track_view
    )
    return property_service.serialize_public_property(prop, detail=True)


@router.patch(
    "/{property_id}",
    response_model=PropertyDetailResponse,
    dependencies=[Depends(require_current_consent)],
    summary="Update an existing property listing",
)
async def update_property(
    property_id: uuid.UUID,
    payload: PropertyUpdate,
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PropertyDetailResponse:
    prop = await property_service.update_property(property_id, payload, current_user, db)
    return PropertyDetailResponse.model_validate(prop)


@router.delete(
    "/{property_id}",
    response_model=PropertySummary,
    summary="Deactivate a property listing",
)
async def deactivate_property(
    property_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> PropertySummary:
    prop = await property_service.update_property(
        property_id, PropertyUpdate(is_active=False), current_user, db
    )
    return PropertySummary.model_validate(prop)


@router.post("/{property_id}/confirm-availability", response_model=PropertyDetailResponse,
             dependencies=[Depends(require_current_consent)])
async def confirm_availability(
    property_id: uuid.UUID, renew_free: bool = Query(False),
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    prop = await property_service.confirm_availability(property_id, current_user, db, renew_free)
    return PropertyDetailResponse.model_validate(prop)


@router.post(
    "/{property_id}/reveal-contact",
    response_model=ContactRevealResponse,
    summary="Log tenant inquiry and reveal landlord phone & WhatsApp link",
)
async def reveal_contact(
    property_id: uuid.UUID,
    payload: ContactRevealRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ContactRevealResponse:
    return await property_service.reveal_property_contact(
        property_id=property_id,
        tenant=current_user,
        payload=payload,
        db=db,
    )


@router.patch("/{property_id}/rental-availability", response_model=PropertyDetailResponse,
              dependencies=[Depends(require_current_consent)])
async def rental_availability(property_id: uuid.UUID, payload: RentalAvailabilityUpdate,
    current_user: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    prop = await property_service.confirm_availability(property_id, current_user, db, availability=payload)
    return PropertyDetailResponse.model_validate(prop)

@router.get("/{property_id}/history")
async def property_history(property_id: uuid.UUID, response: Response,
    offset: int = Query(0, ge=0), limit: int = Query(30, ge=1, le=100),
    actor: User = Depends(require_roles(UserRole.LANDLORD, UserRole.ADMIN)), db: AsyncSession = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    prop = await db.get(Property, property_id)
    if not prop or (prop.owner_id != actor.id and actor.role != UserRole.ADMIN):
        raise HTTPException(404, "Property listing not found.")
    rows = (await db.scalars(select(PropertyLifecycleEvent).where(
        PropertyLifecycleEvent.property_id == property_id
    ).order_by(PropertyLifecycleEvent.created_at.desc(), PropertyLifecycleEvent.id.desc()).offset(offset).limit(limit+1))).all()
    from app.services.property_lifecycle import observed_market_days
    return {**(await observed_market_days(db, property_id)), "created_at": prop.created_at, "items": [{
        "id": row.id, "event_type": row.event_type, "created_at": row.created_at, "rental_status": row.rental_status,
        "upcoming": row.upcoming, "active": row.active, "rent_amount": row.rent_amount,
        "available_from": row.available_from, "confirmed_at": row.confirmed_at, "verified": row.verified,
    } for row in rows[:limit]], "has_more": len(rows)>limit}


@router.get("/{property_id}/interest")
async def get_interest(property_id: uuid.UUID, response: Response,
    tenant: User = Depends(require_roles(UserRole.TENANT)), db: AsyncSession = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    return {"subscribed": bool(await db.get(PropertyInterest, (tenant.id, property_id)))}


@router.put("/{property_id}/interest")
async def subscribe_interest(property_id: uuid.UUID, response: Response,
    tenant: User = Depends(require_roles(UserRole.TENANT)), db: AsyncSession = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    # Lock the property first, matching the availability transition lock order.
    await db.execute(select(Property.id).where(Property.id == property_id).with_for_update())
    await db.execute(select(User.id).where(User.id == tenant.id).with_for_update())
    entry = await db.get(PropertyInterest, (tenant.id, property_id))
    if not entry:
        now = utc_now()
        prop = await db.scalar(select(Property).where(Property.id == property_id,
            *property_service.base_public_conditions(now), property_service.upcoming_condition(now)))
        if not prop:
            raise HTTPException(404, "Upcoming property not found.")
        if (await db.scalar(select(func.count()).select_from(PropertyInterest).where(PropertyInterest.tenant_id == tenant.id))) >= 100:
            raise HTTPException(409, "Remove an existing property interest first.")
        db.add(PropertyInterest(tenant_id=tenant.id, property_id=property_id))
    await db.commit()
    return {"subscribed": True}


@router.delete("/{property_id}/interest")
async def unsubscribe_interest(property_id: uuid.UUID, response: Response,
    tenant: User = Depends(require_roles(UserRole.TENANT)), db: AsyncSession = Depends(get_db)):
    response.headers["Cache-Control"] = "private, no-store"
    await db.execute(select(User.id).where(User.id == tenant.id).with_for_update())
    entry = await db.get(PropertyInterest, (tenant.id, property_id))
    if entry:
        await db.delete(entry)
    await db.commit()
    return {"subscribed": False}


@router.get("/me/interests")
async def list_interests(response: Response,
    tenant: User = Depends(require_roles(UserRole.TENANT)), db: AsyncSession = Depends(get_db)):
    """Always permit unsubscribing, including after an upcoming listing goes offline."""
    response.headers["Cache-Control"] = "private, no-store"
    ids = (await db.scalars(select(PropertyInterest.property_id).where(
        PropertyInterest.tenant_id == tenant.id).order_by(PropertyInterest.created_at.desc()).limit(100))).all()
    visible = dict((await db.execute(select(Property.id, Property.title).where(
        Property.id.in_(ids), *property_service.discoverable_conditions(utc_now())))).all())
    return [{"id": pid, "title": visible.get(pid)} for pid in ids]
