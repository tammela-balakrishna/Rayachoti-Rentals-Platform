"""Property CRUD, priority search query builder, and lead tracking services."""

from datetime import datetime, timedelta, timezone
import math
import re
import urllib.parse
import uuid

from fastapi import HTTPException, status
from sqlalchemy import String, and_, case, cast, func, null, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import joinedload, selectinload

from app.config import settings
from app.services.visit_lifecycle import close_future_visits
from app.services.notification_service import notify_listing
from app.services.property_lifecycle import record_lifecycle
from app.constants import RAYACHOTI_NEIGHBORHOODS
from app.models.inquiry import PropertyInquiry
from app.models.property import (
    BHKType,
    FurnishingType,
    PlanTier,
    Property,
    TargetTenant,
)
from app.models.user import User, UserRole
from app.schemas.property import (
    ContactRevealRequest,
    ContactRevealResponse,
    OwnerPropertyStatsResponse,
    PropertyCreate,
    PropertyDetailResponse,
    PublicPropertyDetailResponse,
    PropertyListResponse,
    PropertySortBy,
    PropertySummary,
    PropertyUpdate,
)

# Confirmation deadlines are evaluated at read time; no scheduler is required.
def aware(value):
    return value.replace(tzinfo=timezone.utc) if value and value.tzinfo is None else value

def expired(value, now):
    return value is not None and aware(value) <= now

def local_date(now):
    return (now + timedelta(hours=5, minutes=30)).date()

def availability_state(prop, now=None):
    now = now or datetime.now(timezone.utc)
    if prop.rental_status == "rented":
        return "rented"
    if not prop.is_active or prop.rental_status != "available":
        return "unavailable"
    if not prop.availability_confirmed_at or not prop.availability_expires_at or expired(prop.availability_expires_at, now) or expired(prop.plan_expires_at, now):
        return "confirmation_pending"
    if prop.availability_upcoming or (prop.available_from and prop.available_from > local_date(now)):
        return "upcoming" if prop.available_from and prop.available_from > local_date(now) else "confirmation_pending"
    return "available_now"

def base_public_conditions(now):
    return [
        Property.is_active.is_(True),
        Property.rental_status == "available",
        Property.owner.has(User.is_active.is_(True)),
        or_(Property.plan_expires_at.is_(None), Property.plan_expires_at > now),
        Property.availability_confirmed_at.is_not(None),
        Property.availability_expires_at > now,
    ]

def now_condition(now):
    return and_(Property.availability_upcoming.is_(False), or_(Property.available_from.is_(None), Property.available_from <= local_date(now)))

def upcoming_condition(now, days=None):
    condition = and_(Property.availability_upcoming.is_(True), Property.available_from > local_date(now))
    return and_(condition, Property.available_from <= local_date(now) + timedelta(days=days)) if days else condition

def public_conditions(now):
    return [*base_public_conditions(now), now_condition(now)]

def discoverable_conditions(now):
    return [*base_public_conditions(now), or_(now_condition(now), upcoming_condition(now))]

PHOTO_LIMITS = {PlanTier.FREE: 5, PlanTier.BOOST: 12, PlanTier.ASSISTED: 20}

def serialize_public_property(prop, detail=False):
    schema = PublicPropertyDetailResponse if detail else PropertySummary
    return schema.model_validate(prop).model_copy(update={
        "images": prop.images[:PHOTO_LIMITS[prop.plan_tier]],
        "video_url": None if prop.plan_tier == PlanTier.FREE else prop.video_url,
    })

def validate_media(tier, images, video):
    limit = PHOTO_LIMITS[tier]
    if len(images) > limit or (tier == PlanTier.FREE and video):
        raise HTTPException(422, f"{tier.value} plan allows {limit} photos" + (" and no video." if tier == PlanTier.FREE else " and one video."))

async def check_free_quota(db, owner_id, exclude_id=None):
    # Serialize publishing against the owning account in PostgreSQL.
    await db.execute(select(User.id).where(User.id == owner_id).with_for_update())
    filters = [Property.owner_id == owner_id, Property.plan_tier == PlanTier.FREE, *discoverable_conditions(datetime.now(timezone.utc))]
    if exclude_id:
        filters.append(Property.id != exclude_id)
    count = (await db.execute(select(func.count(Property.id)).where(*filters))).scalar_one()
    if count >= settings.FREE_PLAN_MAX_ACTIVE_LISTINGS:
        raise HTTPException(402, f"Free plan allows {settings.FREE_PLAN_MAX_ACTIVE_LISTINGS} active available listing(s). Pause an older listing or upgrade.")

SLUG_CLEAN_RE = re.compile(r"[^a-z0-9]+")


def build_property_slug(title: str, neighborhood: str) -> str:
    """Create a URL-safe, collision-resistant SEO slug."""
    base = f"{title}-{neighborhood}".lower()
    cleaned = SLUG_CLEAN_RE.sub("-", base).strip("-")[:180]
    suffix = uuid.uuid4().hex[:6]
    return f"{cleaned or 'rayachoti-rental'}-{suffix}"


def _priority_rank_expr(now: datetime):
    """Order active Assisted > active Boost > Free (or expired paid plans)."""
    is_paid_active = or_(
        Property.plan_expires_at.is_(None),
        Property.plan_expires_at > now,
    )
    return case(
        (and_(Property.plan_tier == PlanTier.ASSISTED, is_paid_active), 1),
        (and_(Property.plan_tier == PlanTier.BOOST, is_paid_active), 2),
        else_=3,
    )


async def create_property(
    owner: User, payload: PropertyCreate, db: AsyncSession, *, active=True, commit=True, actor=None
) -> Property:
    """Create a new property listing while enforcing free-tier anti-spam quota."""
    if owner.role not in {UserRole.LANDLORD, UserRole.ADMIN}:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only landlords or admins can publish property listings.",
        )

    if active and payload.title.strip().casefold().startswith("[test]"):
        raise HTTPException(422, "Test listings must remain private.")
    validate_media(PlanTier.FREE, payload.images, payload.video_url)
    if active and owner.role != UserRole.ADMIN:
        await check_free_quota(db, owner.id)
    now = datetime.now(timezone.utc)

    if payload.available_from and not local_date(now) <= payload.available_from <= local_date(now) + timedelta(days=180):
        raise HTTPException(422, "Choose a move-in date within the next 180 days.")

    prop = Property(
        owner_id=owner.id,
        slug=build_property_slug(payload.title, payload.neighborhood),
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        rent_amount=payload.rent_amount,
        security_deposit=payload.security_deposit,
        bhk_type=payload.bhk_type,
        target_tenant=payload.target_tenant if payload.target_tenant is not None else null(),
        furnishing=payload.furnishing if payload.furnishing is not None else null(),
        neighborhood=payload.neighborhood.strip(),
        landmark=payload.landmark.strip() if payload.landmark else None,
        full_address=payload.full_address.strip() if payload.full_address else None,
        latitude=payload.latitude,
        longitude=payload.longitude,
        images=payload.images,
        video_url=payload.video_url,
        amenities=payload.amenities,
        plan_tier=PlanTier.FREE,
        is_verified=False,
        is_active=active,
        plan_expires_at=now + timedelta(days=settings.FREE_PLAN_DURATION_DAYS),
        available_from=payload.available_from,
        availability_upcoming=bool(payload.available_from and payload.available_from > local_date(now)),
        availability_confirmed_at=now if active else None,
        availability_expires_at=now + timedelta(days=settings.AVAILABILITY_CONFIRMATION_DAYS) if active else None,
    )
    db.add(prop)
    await db.flush()
    record_lifecycle(db, prop, actor or owner, "created")
    if active and not prop.availability_upcoming:
        await notify_listing(db, prop)
    if not commit:
        return prop
    await db.commit()

    stmt = (
        select(Property)
        .options(selectinload(Property.owner))
        .where(Property.id == prop.id)
    )
    return (await db.execute(stmt)).scalar_one()


def locality_aliases(value: str) -> set[str]:
    """Resolve curated English/Telugu locality labels without claiming landmark proximity."""
    normalized = value.strip().casefold()
    matches = {normalized}
    for area in RAYACHOTI_NEIGHBORHOODS:
        labels = {area.name_en, area.name_te, area.slug,
                  *area.name_en.split("/"), *area.name_te.split("/")}
        aliases = {label.strip().casefold() for label in labels}
        if normalized in aliases:
            matches.update(aliases)
    return matches


async def search_properties(
    db: AsyncSession,
    *,
    neighborhoods: list[str] | None = None,
    bhk_types: list[BHKType] | None = None,
    target_tenant: TargetTenant | None = None,
    furnishing: FurnishingType | None = None,
    min_rent: int | None = None,
    max_rent: int | None = None,
    max_move_in: int | None = None,
    amenities: list[str] | None = None,
    verified_only: bool = False,
    plan_tier: PlanTier | None = None,
    q: str | None = None,
    sort_by: PropertySortBy = "recommended",
    upcoming_days: int | None = None,
    page: int = 1,
    page_size: int = 12,
) -> PropertyListResponse:
    """Execute optimized async multi-filter search with paid-plan priority ranking."""
    now = datetime.now(timezone.utc)
    conditions = [*base_public_conditions(now), upcoming_condition(now, upcoming_days)] if upcoming_days else public_conditions(now)

    if neighborhoods:
        normalized = {alias for n in neighborhoods if n.strip() for alias in locality_aliases(n)}
        if normalized:
            conditions.append(func.lower(Property.neighborhood).in_(normalized))

    if bhk_types:
        conditions.append(Property.bhk_type.in_(bhk_types))

    if target_tenant is not None and target_tenant != TargetTenant.ANY:
        conditions.append(
            Property.target_tenant.in_([target_tenant, TargetTenant.ANY])
        )

    if furnishing is not None:
        conditions.append(Property.furnishing == furnishing)

    if min_rent is not None:
        conditions.append(Property.rent_amount >= min_rent)

    if max_rent is not None:
        conditions.append(Property.rent_amount <= max_rent)

    if max_move_in is not None:
        conditions.append(Property.rent_amount + Property.security_deposit <= max_move_in)

    for amenity in set(amenities or []):
        conditions.append(Property.amenities[amenity].as_boolean().is_(True))

    if verified_only:
        conditions.append(Property.is_verified.is_(True))

    if plan_tier is not None:
        conditions.append(Property.plan_tier == plan_tier)

    if q and q.strip():
        # A whole curated locality label (English or Telugu) can match legacy spellings.
        whole_aliases = locality_aliases(q)
        # Otherwise each keyword must match a public field; escape LIKE wildcard input.
        terms = q.split()
        keyword_conditions = []
        for term in terms:
            aliases = locality_aliases(term)
            keyword_conditions.append(or_(
                Property.title.icontains(term, autoescape=True),
                Property.neighborhood.icontains(term, autoescape=True),
                Property.landmark.icontains(term, autoescape=True),
                Property.description.icontains(term, autoescape=True),
                cast(Property.bhk_type, String).icontains(term, autoescape=True),
                func.lower(Property.neighborhood).in_(aliases),
            ))
        conditions.append(or_(
            func.lower(Property.neighborhood).in_(whole_aliases),
            and_(*keyword_conditions),
        ))

    # Compute both counts in a single scan/round trip over the same filtered rows.
    total, verified_total = (await db.execute(
        select(
            func.count(Property.id),
            func.count(Property.id).filter(Property.is_verified.is_(True)),
        ).where(*conditions)
    )).one()
    priority_expr = _priority_rank_expr(now)

    order_clauses = {
        "recommended": (
            priority_expr.asc(),
            Property.is_verified.desc(),
            Property.created_at.desc(),
        ),
        "rent_asc": (Property.rent_amount.asc(), priority_expr.asc()),
        "rent_desc": (Property.rent_amount.desc(), priority_expr.asc()),
        "newest": (Property.created_at.desc(),),
        "confirmed_recently": (Property.availability_confirmed_at.desc(),),
        "move_in_asc": ((Property.rent_amount + Property.security_deposit).asc().nulls_last(), priority_expr.asc()),
    }[sort_by]

    offset = (page - 1) * page_size
    data_stmt = (
        select(Property)
        # A listing has exactly one owner. Join just the public owner fields
        # rather than issuing a second query and loading private account data.
        .options(joinedload(Property.owner).load_only(
            User.id, User.name, User.is_phone_verified
        ))
        .where(*conditions)
        .order_by(*order_clauses, Property.id.asc())
        .offset(offset)
        .limit(page_size)
    )
    items = list((await db.execute(data_stmt)).scalars().all()) if offset < total else []
    total_pages = math.ceil(total / page_size) if total > 0 else 0

    return PropertyListResponse(
        items=[serialize_public_property(item) for item in items],
        total=total,
        verified_total=verified_total,
        page=page,
        page_size=page_size,
        total_pages=total_pages,
    )


async def get_property_by_slug_or_id(
    slug_or_id: str, db: AsyncSession, *, increment_views: bool = True
) -> Property:
    """Fetch an active property by UUID or SEO slug and optionally increment views."""
    stmt = select(Property).options(selectinload(Property.owner)).where(*discoverable_conditions(datetime.now(timezone.utc)))
    try:
        prop_uuid = uuid.UUID(slug_or_id)
        stmt = stmt.where(Property.id == prop_uuid)
    except ValueError:
        stmt = stmt.where(Property.slug == slug_or_id)

    prop = (await db.execute(stmt)).scalar_one_or_none()
    if prop is None or not prop.is_active:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Property listing not found.",
        )

    if increment_views:
        from sqlalchemy import update
        await db.execute(update(Property).where(Property.id == prop.id).values(view_count=Property.view_count + 1))
        await db.commit()
        await db.refresh(prop)
        await db.refresh(prop, attribute_names=["owner"])
        if not prop.owner.is_active or availability_state(prop) not in ("available_now", "upcoming"):
            raise HTTPException(404, "Property listing not found.")

    return prop


async def update_property(
    property_id: uuid.UUID,
    payload: PropertyUpdate,
    actor: User,
    db: AsyncSession, *, commit=True,
) -> Property:
    """Update a property owned by actor (or any property for admins)."""
    stmt = (
        select(Property)
        .options(selectinload(Property.owner))
        .where(Property.id == property_id).with_for_update()
    )
    prop = (await db.execute(stmt)).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="Property listing not found.")
    if prop.owner_id != actor.id and actor.role != UserRole.ADMIN:
        raise HTTPException(status_code=403, detail="Not authorized to modify this listing.")

    updates = payload.model_dump(exclude_unset=True)
    now = datetime.now(timezone.utc)
    if updates.get("images", prop.images) != prop.images or updates.get("video_url", prop.video_url) != prop.video_url:
        # An expired paid plan confers no new paid media rights; owners can reduce media.
        effective = PlanTier.FREE if expired(prop.plan_expires_at, now) else prop.plan_tier
        validate_media(effective, updates.get("images", prop.images), updates.get("video_url", prop.video_url))
    if updates.get("is_active", prop.is_active) and updates.get("title", prop.title).strip().casefold().startswith("[test]"):
        raise HTTPException(422, "Test listings must remain private.")
    if updates.get("is_active") is True and not prop.is_active:
        if prop.rental_status != "available":
            raise HTTPException(409, "Mark the rental available first.")
        if not prop.availability_confirmed_at or not prop.availability_expires_at or expired(prop.plan_expires_at, now) or expired(prop.availability_expires_at, now) or (prop.availability_upcoming and (not prop.available_from or prop.available_from <= local_date(now))):
            raise HTTPException(409, "Confirm availability or renew the expired plan first.")
        if prop.plan_tier == PlanTier.FREE and actor.role != UserRole.ADMIN:
            await check_free_quota(db, prop.owner_id, prop.id)
    before_rent, before_active = prop.rent_amount, prop.is_active
    for field, value in updates.items():
        setattr(prop, field, value)

    if before_rent != prop.rent_amount:
        record_lifecycle(db, prop, actor, "rent_changed", prop.owner.is_active)
    if before_active != prop.is_active:
        if prop.is_active and availability_state(prop, now) == "available_now":
            prop.availability_cycle += 1
            await notify_listing(db, prop)
        record_lifecycle(db, prop, actor, "activated" if prop.is_active else "deactivated", prop.owner.is_active)
    if updates.get("is_active") is False:
        await close_future_visits(db, now, property_id=prop.id)
    if commit:
        await db.commit()
    else:
        await db.flush()
    return (await db.execute(stmt)).scalar_one()


async def confirm_availability(property_id, actor, db, renew_free=False, availability=None, *, commit=True):
    prop = (await db.execute(select(Property).options(selectinload(Property.owner)).where(Property.id == property_id).with_for_update())).scalar_one_or_none()
    if prop is None:
        raise HTTPException(404, "Property listing not found.")
    if prop.owner_id != actor.id and actor.role != UserRole.ADMIN:
        raise HTTPException(403, "Not authorized to confirm this listing.")
    if prop.title.strip().casefold().startswith("[test]"):
        raise HTTPException(422, "Test listings must remain private.")
    if not prop.owner.is_active:
        raise HTTPException(403, "Owner account suspended.")
    now = datetime.now(timezone.utc)
    previous = availability_state(prop, now)
    if availability is not None:
        from app.models.rental_operations import Tenancy
        if availability.status != "rented" and await db.scalar(select(Tenancy.id).where(Tenancy.property_id == prop.id, Tenancy.status == "active")):
            raise HTTPException(409, "End the active tenancy before relisting.")
        today = local_date(now)
        if availability.available_from and not today <= availability.available_from <= today + timedelta(days=180):
            raise HTTPException(422, "Choose a move-in date within the next 180 days.")
        upcoming = availability.status == "upcoming" or bool(availability.available_from and availability.available_from > today)
        if upcoming and (not availability.available_from or availability.available_from <= today):
            raise HTTPException(422, "Upcoming vacancies must have a future date.")
        prop.rental_status = "available" if upcoming else availability.status
        prop.available_from = availability.available_from
        prop.availability_upcoming = upcoming
        if prop.rental_status != "available":
            prop.is_active = False
            await close_future_visits(db, now, property_id=prop.id)
            record_lifecycle(db, prop, actor, "availability_changed")
            if commit:
                await db.commit()
            else:
                await db.flush()
            return prop
        renew_free = availability.renew_free
    elif prop.rental_status != "available":
        raise HTTPException(409, "Mark the rental available first.")
    elif prop.availability_upcoming:
        raise HTTPException(409, "Explicitly choose Available Now or a future date in Update rental availability.")
    if expired(prop.plan_expires_at, now):
        if prop.plan_tier != PlanTier.FREE and not renew_free:
            raise HTTPException(409, "Paid plan expired. Renew the paid plan or explicitly renew as Free.")
        validate_media(PlanTier.FREE, prop.images, prop.video_url)
        prop.plan_tier = PlanTier.FREE
        prop.plan_expires_at = now + timedelta(days=settings.FREE_PLAN_DURATION_DAYS)
    elif renew_free and prop.plan_tier != PlanTier.FREE:
        raise HTTPException(409, "An active paid plan cannot be discarded.")
    if prop.plan_tier == PlanTier.FREE:
        validate_media(PlanTier.FREE, prop.images, prop.video_url)
        if actor.role != UserRole.ADMIN:
            await check_free_quota(db, prop.owner_id, prop.id)
        # Deliberate confirmation also renews the Free advertising window.
        prop.plan_expires_at = now + timedelta(days=settings.FREE_PLAN_DURATION_DAYS)
    prop.availability_confirmed_at = now
    prop.availability_expires_at = now + timedelta(days=settings.AVAILABILITY_CONFIRMATION_DAYS)
    prop.is_active = True
    if not prop.availability_upcoming:
        if previous != "available_now":
            prop.availability_cycle += 1
        await notify_listing(db, prop)
    record_lifecycle(db, prop, actor, "availability_confirmed")
    if commit:
        await db.commit()
    else:
        await db.flush()
    return prop


async def list_owner_properties(
    owner: User, db: AsyncSession
) -> list[OwnerPropertyStatsResponse]:
    """List properties for landlord (or all properties for admin) with inquiry counts."""
    stmt = (
        select(
            Property,
            func.count(PropertyInquiry.id).label("inquiry_count"),
        )
        .options(selectinload(Property.owner))
        .outerjoin(PropertyInquiry, PropertyInquiry.property_id == Property.id)
        .group_by(Property.id)
        .order_by(Property.created_at.desc())
    )
    if owner.role != UserRole.ADMIN:
        stmt = stmt.where(Property.owner_id == owner.id)

    rows = (await db.execute(stmt)).all()
    results: list[OwnerPropertyStatsResponse] = []
    for prop, inquiry_count in rows:
        detail = PropertyDetailResponse.model_validate(prop).model_dump()
        detail["inquiry_count"] = int(inquiry_count or 0)
        results.append(OwnerPropertyStatsResponse(**detail))
    return results


async def reveal_property_contact(
    property_id: uuid.UUID,
    tenant: User,
    payload: ContactRevealRequest,
    db: AsyncSession,
) -> ContactRevealResponse:
    """Log tenant inquiry and reveal owner phone + WhatsApp deep link."""
    stmt = (
        select(Property)
        .options(selectinload(Property.owner))
        .where(Property.id == property_id, *discoverable_conditions(datetime.now(timezone.utc)))
    )
    prop = (await db.execute(stmt)).scalar_one_or_none()
    if prop is None:
        raise HTTPException(status_code=404, detail="Active property listing not found.")

    owner_phone = prop.owner.phone
    if not owner_phone:
        raise HTTPException(status_code=409, detail="Owner contact is unavailable.")

    inquiry = PropertyInquiry(
        property_id=prop.id,
        tenant_id=tenant.id,
        inquiry_type=payload.inquiry_type,
        message=payload.message.strip() if payload.message else None,
    )
    db.add(inquiry)
    if tenant.role == UserRole.TENANT:
        from app.services.rental_operations import ensure_lead
        await ensure_lead(db, prop.id, tenant.id)
    await db.commit()
    await db.refresh(inquiry)

    digits = re.sub(r"\D+", "", owner_phone)
    wa_text = urllib.parse.quote(
        f"Hello {prop.owner.name}, I saw your rental listing '{prop.title}' "
        f"in {prop.neighborhood}, Rayachoti on Rayachoti Rentals."
    )
    return ContactRevealResponse(
        property_id=prop.id,
        owner_name=prop.owner.name,
        owner_phone=owner_phone,
        whatsapp_url=f"https://wa.me/{digits}?text={wa_text}",
        inquiry_id=inquiry.id,
    )

