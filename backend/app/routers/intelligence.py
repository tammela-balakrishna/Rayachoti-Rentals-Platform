"""Owner-declared passport facts and aggregate market intelligence."""
from typing import Literal
from datetime import datetime
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import select, func, and_
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.models.base import utc_now
from app.models.property import Property
from app.models.user import User, UserRole
from app.models.field_visit import FieldVerification, FieldVerificationStatus
from app.models.market_intelligence import PropertyPassport, ProviderUsage
from app.models.market import VacancyReport
from app.models.notification import Notification
from app.models.auth_attempt import AuthAttempt
from app.routers.market import owned_property, private, owner, admin
from app.services.property_service import discoverable_conditions, public_conditions, availability_state
from app.services.market_intelligence import demand_snapshot, AREAS
from app.services.discovery_service import geocode_landmark, in_area
from app.routers.discovery import provider_allowed
from app.config import settings
from app.utils.deps import require_roles

router=APIRouter(prefix="/intelligence",tags=["Property passport and analytics"])

class PassportFacts(BaseModel):
    model_config=ConfigDict(extra="forbid",str_strip_whitespace=True)
    water_source: Literal["municipal","borewell","both","other"] | None=None
    water_schedule: str | None=Field(None,max_length=120)
    electricity: Literal["regular","intermittent"] | None=None
    power_backup: bool | None=None
    car_parking: bool | None=None
    bike_parking: bool | None=None
    road_access: Literal["car_accessible","two_wheeler_only","walking_only"] | None=None
    ventilation: Literal["good","moderate","limited"] | None=None
    natural_light: Literal["good","moderate","limited"] | None=None
    floor: int | None=Field(None,ge=0,le=30,strict=True)
    lift: bool | None=None
    mobile_network: str | None=Field(None,max_length=100)
    internet: str | None=Field(None,max_length=100)
    maintenance_monthly: int | None=Field(None,ge=0,le=100000,strict=True)
    additional_charges: str | None=Field(None,max_length=160)
    nearby_school: str | None=Field(None,max_length=100)
    nearby_hospital: str | None=Field(None,max_length=100)
    nearby_market: str | None=Field(None,max_length=100)
    nearby_transport: str | None=Field(None,max_length=100)

    @field_validator("water_schedule","mobile_network","internet","additional_charges","nearby_school","nearby_hospital","nearby_market","nearby_transport")
    @classmethod
    def no_contact_details(cls,v):
        import re
        if v and re.search(r"\d{7,}|@|https?://",v):
            raise ValueError("Use public amenities or landmarks, not contact details or links.")
        return v

class VerifyInput(BaseModel):
    model_config=ConfigDict(extra="forbid")
    inspection_id: uuid.UUID
    fields: list[str]=Field(min_length=1,max_length=20)


async def passport_view(db,prop,passport):
    latest=await db.scalar(select(FieldVerification.completed_at).where(FieldVerification.property_id==prop.id,
       FieldVerification.status==FieldVerificationStatus.VERIFIED).order_by(FieldVerification.completed_at.desc()).limit(1))
    valid = bool(prop.is_verified and passport and passport.verified_at)
    if valid and passport.inspection_id:
        valid=bool(await db.scalar(select(FieldVerification.id).where(FieldVerification.id==passport.inspection_id,
            FieldVerification.status==FieldVerificationStatus.VERIFIED)))
    return {"property_id":prop.id,"facts":passport.facts if passport else {},
        "verified_fields":passport.verified_fields if valid else [],
        "verified_at":passport.verified_at if valid else None,
        "inspection_verified_at":latest if prop.is_verified else None,
        "rent_amount":prop.rent_amount,"security_deposit":prop.security_deposit,
        "furnishing":prop.furnishing.value if prop.furnishing else None}


@router.get("/passport/{pid}")
async def public_passport(pid:uuid.UUID,response:Response,db:AsyncSession=Depends(get_db)):
    private(response)
    prop=await db.scalar(select(Property).where(Property.id==pid,*discoverable_conditions(utc_now())))
    if not prop: raise HTTPException(404,"Property not found.")
    return await passport_view(db,prop,await db.get(PropertyPassport,pid))


@router.get("/passport/{pid}/manage")
async def manage_passport(pid:uuid.UUID,response:Response,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    private(response)
    prop=await owned_property(db,pid,user)
    return await passport_view(db,prop,await db.get(PropertyPassport,pid))


@router.put("/passport/{pid}")
async def update_passport(pid:uuid.UUID,payload:PassportFacts,response:Response,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    private(response)
    prop=await owned_property(db,pid,user)
    await db.execute(select(Property.id).where(Property.id==pid).with_for_update())
    p=await db.get(PropertyPassport,pid)
    if p is None:
        p=PropertyPassport(property_id=pid,facts={},verified_fields=[]);db.add(p)
    facts=payload.model_dump(exclude_none=True)
    p.verified_fields=[k for k in p.verified_fields if k in facts and facts[k]==p.facts.get(k)]
    if not p.verified_fields: p.verified_at=None;p.verifier_id=None;p.inspection_id=None
    p.facts=facts
    await db.commit()
    return await passport_view(db,prop,p)


@router.post("/passport/{pid}/verify")
async def verify_passport(pid:uuid.UUID,payload:VerifyInput,response:Response,user:User=Depends(admin),db:AsyncSession=Depends(get_db)):
    private(response)
    prop=await owned_property(db,pid,user)
    await db.execute(select(Property.id).where(Property.id==pid).with_for_update())
    inspection=await db.get(FieldVerification,payload.inspection_id)
    p=await db.get(PropertyPassport,pid)
    if not prop.is_verified or not inspection or inspection.property_id!=pid or inspection.status!=FieldVerificationStatus.VERIFIED or not inspection.completed_at:
        raise HTTPException(409,"Completed verified inspection for this property required.")
    if not p or not set(payload.fields)<=set(p.facts):
        raise HTTPException(422,"Verify only declared passport facts.")
    p.verified_fields=sorted(set(payload.fields));p.verifier_id=user.id;p.inspection_id=inspection.id;p.verified_at=utc_now()
    await db.commit()
    return await passport_view(db,prop,p)


@router.get("/passport/{pid}/inspections")
async def passport_inspections(pid:uuid.UUID,response:Response,user:User=Depends(admin),db:AsyncSession=Depends(get_db)):
    private(response)
    await owned_property(db,pid,user)
    result=(await db.execute(select(FieldVerification.id,FieldVerification.completed_at).where(
        FieldVerification.property_id==pid,FieldVerification.status==FieldVerificationStatus.VERIFIED,
        FieldVerification.completed_at.is_not(None)).order_by(FieldVerification.completed_at.desc()).limit(30))).all()
    return [{"id":r.id,"completed_at":r.completed_at} for r in result]


@router.get("/demand")
async def demand(response:Response,days:int=Query(30,ge=30,le=90),user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    private(response)
    if days not in (30,90): raise HTTPException(422,"Choose 30 or 90 days.")
    return await demand_snapshot(db,days)


@router.get("/locality-position/{slug}")
async def locality_position(slug: str,response:Response,user:User=Depends(owner),db:AsyncSession=Depends(get_db)):
    """Resolve only a curated public locality, with the existing provider quota."""
    private(response)
    if slug not in AREAS: raise HTTPException(404,"Unknown locality.")
    if not settings.GEOAPIFY_API_KEY or not await provider_allowed(db,user,"demand-geocode"):
        return {"position":None,"source":"unavailable"}
    area=AREAS[slug]
    places,source=await geocode_landmark(area.name_en,require_formatted=True)
    import re
    def normalize(value): return re.sub(r"[^a-z0-9]", "",value.lower())
    wanted=normalize(area.name_en)
    for place in places:
        # Reject generic city results and never manufacture coordinates.
        if wanted in normalize(place["label"]) and in_area(place["lat"],place["lon"]):
            return {"position":{"lat":round(place["lat"],2),"lon":round(place["lon"],2),"source":"geoapify"},"source":"geoapify"}
    return {"position":None,"source":"unavailable"}


@router.get("/operations")
async def operations(response:Response,user:User=Depends(admin),db:AsyncSession=Depends(get_db)):
    private(response)
    active=await db.scalar(select(func.count()).select_from(Property).where(Property.is_active.is_(True)))
    available=await db.scalar(select(func.count()).select_from(Property).where(*public_conditions(utc_now())))
    reports=dict((await db.execute(select(VacancyReport.status,func.count()).group_by(VacancyReport.status))).all())
    agent_rows=(await db.execute(select(VacancyReport.assigned_agent_id,VacancyReport.status,func.count()).where(
        VacancyReport.assigned_agent_id.is_not(None)).group_by(VacancyReport.assigned_agent_id,VacancyReport.status))).all()
    from datetime import timedelta
    from app.services.property_service import local_date
    usage=(await db.execute(select(ProviderUsage.feature,ProviderUsage.source,func.sum(ProviderUsage.responses)).where(ProviderUsage.day>=local_date(utc_now())-timedelta(days=29)).group_by(ProviderUsage.feature,ProviderUsage.source))).all()
    coverage=(await db.execute(select(VacancyReport.neighborhood_slug,func.count()).group_by(VacancyReport.neighborhood_slug))).all()
    return {"provider_responses_30d":[{"feature":r[0],"source":r[1],"count":r[2]} for r in usage],"survey_coverage":[{"locality":r[0],"reports":r[1]} for r in coverage],"active_flagged":active,"available_now":available,"not_available_now":active-available,
        "report_status":reports,"agent_queue":[{"agent_id":r[0],"status":r[1],"count":r[2]} for r in agent_rows],
        "push_pending":await db.scalar(select(func.count()).select_from(Notification).where(Notification.push_done.is_(False))),
        "push_closed":await db.scalar(select(func.count()).select_from(Notification).where(Notification.push_done.is_(True))),
        "push_retried":await db.scalar(select(func.count()).select_from(Notification).where(Notification.push_attempts>0))}


@router.get("/listing-review")
async def listing_review(response:Response,scope:Literal["all","needs_review"]="needs_review",
                         offset:int=Query(0,ge=0,le=100000),limit:int=Query(20,ge=1,le=50),
                         user:User=Depends(admin),db:AsyncSession=Depends(get_db)):
    """Private freshness queue; precise addresses, contacts and tenant data excluded."""
    private(response)
    now=utc_now()
    query=select(Property.id,Property.title,Property.neighborhood,Property.rental_status,
        Property.is_active,Property.availability_upcoming,Property.available_from,
        Property.availability_confirmed_at,Property.availability_expires_at,
        Property.plan_expires_at,Property.is_verified,User.is_active.label("owner_active")).join(User,User.id==Property.owner_id)
    if scope=="needs_review":
        # Include active listings not actually available now, including upcoming,
        # disabled-owner and expired confirmation cases; paused listings are in All.
        query=query.where(Property.is_active.is_(True),
                          func.coalesce(and_(*public_conditions(now)),False).is_(False))
    rows=(await db.execute(query.order_by(Property.created_at.desc(),Property.id).offset(offset).limit(limit+1))).all()
    return {"items":[{"id":r.id,"title":r.title,"neighborhood":r.neighborhood,
            "state":availability_state(r,now) if r.owner_active else "unavailable",
            "verified":r.is_verified,"confirmed_at":r.availability_confirmed_at,
            "expected_date":r.available_from,"confirmation_expires_at":r.availability_expires_at}
            for r in rows[:limit]],"has_more":len(rows)>limit}

