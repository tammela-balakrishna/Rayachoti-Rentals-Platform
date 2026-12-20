"""Private voice draft, digest preference/inbox and visit planning APIs."""
from typing import Literal
from datetime import datetime, timedelta
import uuid
from fastapi import APIRouter,Depends,Response,HTTPException
from pydantic import BaseModel,ConfigDict,Field,field_validator
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.config import settings
from app.constants import RAYACHOTI_NEIGHBORHOODS,SEARCH_AMENITIES
from app.models.base import utc_now
from app.models.market_automation import DigestPreference,DigestIssue
from app.models.property import Property,BHKType
from app.models.saved_property import SavedProperty
from app.models.rental_requirement import RentalRequirement
from app.models.property_lifecycle import PropertyInterest
from app.models.notification import Notification, ListingAlert
from app.models.property_visit import PropertyVisitBooking,PropertyVisitSlot
from app.models.user import User,UserRole
from app.routers.discovery import provider_allowed
from app.services.property_service import public_conditions, aware
from app.services.discovery_service import in_area
from app.services.market_automation import next_allowed
from app.services.voice_listing import voice_draft
from app.utils.deps import require_roles
router=APIRouter(prefix="/automation",tags=["Rental productivity"])
tenant=require_roles(UserRole.TENANT)
landlord=require_roles(UserRole.LANDLORD)

class TenantOverview(BaseModel):
    saved_count: int
    open_requirements: int
    vacancy_subscriptions: int
    future_visits: int
    unread_notifications: int
    listing_alerts_enabled: bool
    digest_enabled: bool
    digest_cadence: Literal["daily", "weekly"] | None = None
    next_digest_at: datetime | None = None


@router.get("/tenant-overview", response_model=TenantOverview)
async def tenant_overview(response: Response, user: User = Depends(tenant), db: AsyncSession = Depends(get_db)):
    """One private snapshot of the signed-in tenant's existing tools."""
    response.headers["Cache-Control"] = "private, no-store"
    now = utc_now()
    def count(model, *conditions):
        return select(func.count()).select_from(model).where(*conditions).scalar_subquery()
    visits = (select(func.count()).select_from(PropertyVisitBooking)
              .join(PropertyVisitSlot, PropertyVisitSlot.id == PropertyVisitBooking.slot_id)
              .join(Property, Property.id == PropertyVisitSlot.property_id)
              .where(PropertyVisitBooking.tenant_id == user.id,
                     PropertyVisitBooking.status.in_(("pending", "confirmed")),
                     PropertyVisitSlot.starts_at > now, *public_conditions(now)).scalar_subquery())
    row = (await db.execute(select(
        count(SavedProperty, SavedProperty.tenant_id == user.id).label("saved_count"),
        count(RentalRequirement, RentalRequirement.tenant_id == user.id,
              RentalRequirement.closed_at.is_(None), RentalRequirement.expires_at > now).label("open_requirements"),
        count(PropertyInterest, PropertyInterest.tenant_id == user.id).label("vacancy_subscriptions"),
        visits.label("future_visits"),
        count(Notification, Notification.user_id == user.id, Notification.read_at.is_(None)).label("unread_notifications"),
    ))).mappings().one()
    alert = await db.get(ListingAlert, user.id)
    digest = await db.get(DigestPreference, user.id)
    return TenantOverview(**dict(row), listing_alerts_enabled=bool(alert and alert.enabled),
                          digest_enabled=bool(digest and digest.enabled),
                          digest_cadence=digest.cadence if digest and digest.enabled else None,
                          next_digest_at=digest.next_run_at if digest and digest.enabled else None)


class DigestInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    enabled:bool=False
    cadence:Literal["daily","weekly"]="daily"
    neighborhood_slug:str|None=None
    bhk_type:BHKType|None=None
    max_rent:int|None=Field(None,ge=1,le=500000,strict=True)
    amenities:list[str]=Field(default_factory=list,max_length=5)
    quiet_start:int=Field(22,ge=0,le=23,strict=True)
    quiet_end:int=Field(8,ge=0,le=23,strict=True)
    @field_validator("neighborhood_slug")
    @classmethod
    def locality(cls,v):
        if v is not None and v not in {a.slug for a in RAYACHOTI_NEIGHBORHOODS}: raise ValueError("Unknown locality")
        return v
    @field_validator("amenities")
    @classmethod
    def known_amenities(cls,v):
        if set(v)-SEARCH_AMENITIES: raise ValueError("Unknown amenity")
        return list(dict.fromkeys(v))

def preference(pref):
    return {**(DigestInput.model_validate(pref,from_attributes=True).model_dump() if pref else DigestInput().model_dump()),
            "next_run_at":pref.next_run_at if pref else None}

@router.get("/digest")
async def get_digest(response:Response,user:User=Depends(tenant),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    return preference(await db.get(DigestPreference,user.id))

@router.put("/digest")
async def put_digest(data:DigestInput,response:Response,user:User=Depends(tenant),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    await db.execute(select(User.id).where(User.id==user.id).with_for_update())
    pref=await db.get(DigestPreference,user.id,with_for_update=True)
    if not pref:
        pref=DigestPreference(user_id=user.id);db.add(pref)
    was_enabled=pref.enabled
    old_cadence=pref.cadence
    for k,v in data.model_dump(mode="json").items(): setattr(pref,k,v)
    if not data.enabled: pref.next_run_at=None
    else:
        now=utc_now()
        if not was_enabled or pref.next_run_at is None or old_cadence!=pref.cadence:
            due=aware(pref.last_run_at)+timedelta(days=7 if pref.cadence=="weekly" else 1) if pref.last_run_at else now
        else:
            due=aware(pref.next_run_at)
        pref.next_run_at=next_allowed(pref,max(now,due))
    await db.commit()
    return preference(pref)

@router.get("/digest/issues")
async def issues(response:Response,user:User=Depends(tenant),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    rows=(await db.scalars(select(DigestIssue).where(DigestIssue.user_id==user.id).order_by(DigestIssue.created_at.desc()).limit(20))).all()
    ids={uuid.UUID(pid) for row in rows for pid in row.property_ids}
    props=(await db.scalars(select(Property).where(Property.id.in_(ids),*public_conditions(utc_now())))).all() if ids else []
    current={str(p.id):p for p in props}
    return [{"id":row.id,"created_at":row.created_at,"items":[{"id":current[pid].id,"title":current[pid].title,
        "neighborhood":current[pid].neighborhood,"rent_amount":current[pid].rent_amount} for pid in row.property_ids if pid in current]} for row in rows]

class VoiceInput(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    text:str=Field(min_length=3,max_length=1500)

@router.post("/voice-draft")
async def draft(data:VoiceInput,response:Response,user:User=Depends(landlord),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    # Redact obvious phone numbers/email before sending untrusted transcript to provider.
    import re
    safe=re.sub(r"\b[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}\b","[redacted]",data.text)
    safe=re.sub(r"(?<!\d)(?:\+91[ -]?)?[6-9]\d{9}(?!\d)","[redacted]",safe)
    from app.services.market_intelligence import record_provider_response
    permitted=await provider_allowed(db,user,"voice-draft-count")
    result,source=await voice_draft(safe,bool(permitted and settings.GEMINI_API_KEY and await provider_allowed(db,user,"gemini-listing")))
    if permitted: await record_provider_response(db,"voice_listing",source)
    fields=result.model_dump(mode="json",exclude_none=True,exclude_defaults=True)
    return {"draft":fields,"source":source,"missing":[k for k in ("title","neighborhood_slug","bhk_type","rent_amount","security_deposit","furnishing") if k not in fields]}

def route_point(prop,starts_at=None,booking_id=None):
    lat,lon=prop.latitude,prop.longitude
    ok=lat is not None and lon is not None and in_area(lat,lon)
    return {"property_id":prop.id,"title":prop.title,"neighborhood":prop.neighborhood,
            "lat":round(lat,2) if ok else None,"lon":round(lon,2) if ok else None,
            "starts_at":starts_at,"booking_id":booking_id}

@router.get("/visit-plan")
async def visit_plan(response:Response,user:User=Depends(tenant),db:AsyncSession=Depends(get_db)):
    response.headers["Cache-Control"]="private, no-store"
    now=utc_now()
    bookings=(await db.execute(select(Property,PropertyVisitSlot.starts_at,PropertyVisitBooking.id)
        .join(PropertyVisitSlot,PropertyVisitSlot.property_id==Property.id)
        .join(PropertyVisitBooking,PropertyVisitBooking.slot_id==PropertyVisitSlot.id)
        .where(PropertyVisitBooking.tenant_id==user.id,PropertyVisitBooking.status=="confirmed",
               PropertyVisitSlot.starts_at>now,*public_conditions(now))
        .order_by(PropertyVisitSlot.starts_at).limit(50))).all()
    saved=(await db.scalars(select(Property).join(SavedProperty,SavedProperty.property_id==Property.id)
        .where(SavedProperty.tenant_id==user.id,*public_conditions(now)).order_by(SavedProperty.created_at.desc()).limit(100))).all()
    return {"appointments":[route_point(p,t,b) for p,t,b in bookings],
            "shortlist":[route_point(p) for p in saved],"coordinate_precision":"approximate 1 km grid"}

class RouteInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    property_ids:list[uuid.UUID]=Field(min_length=2,max_length=10)
    mode:Literal["walk","motorcycle","drive"]="walk"

@router.post("/visit-route")
async def visit_route(data:RouteInput,response:Response,user:User=Depends(tenant),db:AsyncSession=Depends(get_db)):
    """Route only this tenant's eligible coarse grid cells, never private addresses."""
    import httpx,math
    response.headers["Cache-Control"]="private, no-store"
    plan=await visit_plan(response,user,db)
    points={p["property_id"]:p for p in plan["shortlist"]+plan["appointments"]}
    if any(pid not in points for pid in data.property_ids): raise HTTPException(404,"One or more visits are no longer available.")
    selected=[points[pid] for pid in data.property_ids]
    if any(p["lat"] is None for p in selected): return {"source":"unavailable","legs":[]}
    if not settings.GEOAPIFY_API_KEY or not await provider_allowed(db,user,"visit-route"):
        return {"source":"unavailable","legs":[]}
    try:
        async with httpx.AsyncClient(timeout=5,follow_redirects=False,trust_env=False) as client:
            r=await client.get("https://api.geoapify.com/v1/routing",params={
                "waypoints":"|".join(f'{p["lat"]},{p["lon"]}' for p in selected),
                "mode":data.mode,"apiKey":settings.GEOAPIFY_API_KEY})
            r.raise_for_status()
            legs=r.json()["features"][0]["properties"]["legs"]
            if len(legs)!=len(selected)-1: raise ValueError("Invalid legs")
            output=[]
            for leg in legs:
                distance,seconds=float(leg["distance"]),float(leg["time"])
                if not all(math.isfinite(x) and x>=0 for x in (distance,seconds)): raise ValueError("Invalid route")
                output.append({"distance_km":round(distance/1000,2),"minutes":math.ceil(seconds/60)})
            return {"source":"geoapify","legs":output}
    except (httpx.HTTPError,ValueError,TypeError,KeyError,IndexError,AttributeError,OverflowError):
        return {"source":"unavailable","legs":[]}
