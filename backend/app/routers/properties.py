"""Property CRUD, optimized Rayachoti multi-filter search, and contact reveal routes."""

import uuid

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
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=12, ge=1, le=50),
    db: AsyncSession = Depends(get_db),
) -> PropertyListResponse:
    if min_rent is not None and max_rent is not None and min_rent > max_rent:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="min_rent cannot be greater than max_rent.",
        )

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
