"""Permanent property identity and private, consent-gated owner acquisition."""
import base64
import binascii
import hashlib
import io
import re
import uuid
from datetime import datetime, timedelta
from urllib.parse import urlsplit
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.constants import RAYACHOTI_NEIGHBORHOODS
from app.database import get_db
from app.models.base import utc_now
from app.models.market import PropertyQRDay, VacancyReport, VacancyAudit, VacancyAbuse
from app.models.property import Property, BHKType
from app.models.user import User, UserRole
from app.services.auth_rate_limit import rate_limit
from app.services.property_service import availability_state, discoverable_conditions, local_date, locality_aliases, aware
from app.utils.deps import require_roles, get_current_user

router = APIRouter(prefix="/market", tags=["Rental market"])
owner = require_roles(UserRole.LANDLORD, UserRole.ADMIN)
staff = require_roles(UserRole.FIELD_AGENT, UserRole.ADMIN)
admin = require_roles(UserRole.ADMIN)
participant = require_roles(UserRole.TENANT, UserRole.LANDLORD)
AREAS = {a.slug: a for a in RAYACHOTI_NEIGHBORHOODS}


def private(response):
    response.headers["Cache-Control"] = "private, no-store"


async def owned_property(db, pid, user):
    prop = await db.get(Property, pid)
    if not prop or (prop.owner_id != user.id and user.role != UserRole.ADMIN):
        raise HTTPException(404, "Property not found.")
    return prop


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)


def locality(value):
    if value is not None and value not in AREAS:
        raise ValueError("Choose a Rayachoti locality.")
    return value


@router.get("/qr/{pid}")
async def qr_status(pid: uuid.UUID, response: Response, db: AsyncSession = Depends(get_db)):
    """Stable UUID landing status; dormant properties disclose no residential details."""
    private(response)
    prop = await db.get(Property, pid)
    if not prop:
        raise HTTPException(404, "Property not found.")
    enabled = await db.scalar(select(User.is_active).where(User.id == prop.owner_id))
    state = availability_state(prop) if enabled else "unavailable"
    public = state in ("available_now", "upcoming")
    return {"id": pid, "state": state, "title": prop.title if public else None,
            "neighborhood": prop.neighborhood if public else None,
            "property_path": f"/properties/{pid}" if public else None,
            "available_from": prop.available_from if public else None}


@router.post("/qr/{pid}/scan")
async def qr_scan(pid: uuid.UUID, request: Request, response: Response, db: AsyncSession = Depends(get_db)):
    private(response)
    # Client address is HMACed by the existing bounded rate limiter, never persisted raw.
    identifier = request.client.host if request.client else "unknown"
    await rate_limit(db, "qr-scan", identifier, 60)
    if not await db.scalar(select(Property.id).where(Property.id == pid)):
        raise HTTPException(404, "Property not found.")
    table = PropertyQRDay.__table__
    insert = sqlite_insert if db.get_bind().dialect.name == "sqlite" else pg_insert
    day = local_date(utc_now())
    await db.execute(insert(table).values(property_id=pid, day=day, scans=1).on_conflict_do_update(
        index_elements=[table.c.property_id, table.c.day], set_={"scans": table.c.scans + 1}))
    await db.commit()
    return {"ok": True}


@router.get("/properties/{pid}/qr")
async def owner_qr(pid: uuid.UUID, response: Response, actor: User = Depends(owner), db: AsyncSession = Depends(get_db)):
    private(response)
    prop = await owned_property(db, pid, actor)
    # Never derive a QR destination from request Host or user input.
    origin = settings.FCM_SITE_URL.rstrip("/")
    parsed = urlsplit(origin)
    if parsed.scheme != "https" or not parsed.hostname or parsed.path or parsed.query or parsed.fragment or parsed.username or parsed.password:
        raise HTTPException(503, "Public site URL is not configured safely.")
    url = f"{origin}/p/{pid}"
    import qrcode
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    days = (await db.execute(select(PropertyQRDay.day, PropertyQRDay.scans).where(
        PropertyQRDay.property_id == pid, PropertyQRDay.day >= local_date(utc_now())-timedelta(days=29)
    ).order_by(PropertyQRDay.day))).all()
    return {"id": pid, "url": url, "matrix": qr.get_matrix(), "title": prop.title,
            "scans_30d": sum(r.scans for r in days), "days": [{"day": r.day, "scans": r.scans} for r in days]}


class ReportInput(Strict):
    neighborhood_slug: str
    landmark: str = Field(min_length=3, max_length=160)
    bhk_type: BHKType
    photo_base64: str | None = Field(None, max_length=400000)
    _area = field_validator("neighborhood_slug")(locality)


class ReportAction(Strict):
    action: Literal["assign", "review", "contacted", "approve", "reject", "follow_up"]
    agent_id: uuid.UUID | None = None
    owner_id: uuid.UUID | None = None
    note: str | None = Field(None, max_length=500)
    follow_up_at: datetime | None = None


class ConsentInput(Strict):
    accepted: Literal[True]


class AttachInput(Strict):
    property_id: uuid.UUID


class AbuseInput(Strict):
    reason: str = Field(min_length=5, max_length=300)


def safe_photo(value):
    if not value:
        return None
    from PIL import Image, ImageOps
    try:
        data = base64.b64decode(value, validate=True)
        if len(data) > 300000:
            raise ValueError("image too large")
        with Image.open(io.BytesIO(data)) as img:
            if img.format not in ("JPEG", "PNG", "WEBP") or img.width*img.height > 10_000_000:
                raise ValueError("unsupported image")
            img = ImageOps.exif_transpose(img).convert("RGB")
            img.thumbnail((640, 640))
            out = io.BytesIO()
            img.save(out, format="JPEG", quality=70, optimize=True)
        if out.tell() > 120000:
            raise ValueError("thumbnail too large")
        return base64.b64encode(out.getvalue()).decode("ascii")
    except (ValueError, OSError, binascii.Error, Image.DecompressionBombError):
        raise HTTPException(422, "Use a small JPEG, PNG or WebP image without private information.")


def audit(db, report, user, action):
    db.add(VacancyAudit(report_id=report.id, actor_id=user.id, action=action))


def report_out(r, actor, abuse_count=0):
    privileged = actor.role == UserRole.ADMIN or (actor.role == UserRole.FIELD_AGENT and r.assigned_agent_id == actor.id)
    return {"id": r.id, "status": r.status, "neighborhood_slug": r.neighborhood_slug,
            "landmark": r.landmark, "bhk_type": r.bhk_type, "created_at": aware(r.created_at),
            "assigned_agent_id": r.assigned_agent_id if privileged else None,
            "owner_consented": bool(r.owner_consented_at), "can_consent": r.owner_id == actor.id and r.status=="owner_contacted" and not r.owner_consented_at, "owner_nominated": bool(r.owner_id), "can_attach": r.owner_id == actor.id and r.status == "approved",
            "property_id": r.property_id if r.owner_id == actor.id or privileged else None,
            "follow_up_at": aware(r.follow_up_at) if privileged else None,
            "note": r.review_note if privileged else None, "abuse_count": abuse_count if privileged else 0}


async def locked_report(db, rid):
    r = await db.scalar(select(VacancyReport).where(VacancyReport.id == rid).with_for_update())
    if not r:
        raise HTTPException(404, "Report not found.")
    return r


def may_read(r, user):
    return (r.reporter_id == user.id or r.owner_id == user.id or user.role == UserRole.ADMIN or
            (user.role == UserRole.FIELD_AGENT and r.assigned_agent_id == user.id))


@router.post("/reports", status_code=201)
async def submit_report(payload: ReportInput, response: Response, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    await rate_limit(db, "vacancy-report", str(user.id), 5)
    if re.search(r"\d{7,}|@|https?://", payload.landmark):
        raise HTTPException(422, "Describe a public landmark only; do not enter contact details or links.")
    # Exact normalized duplicates within 30 days; fuzzy review remains a staff task.
    norm = re.sub(r"[^\w]+", "", payload.landmark.casefold())
    fingerprint = hashlib.sha256(f"{payload.neighborhood_slug}:{payload.bhk_type.value}:{norm}".encode()).hexdigest()
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    # Do not reveal the reporting person's identity or existing report ID.
    if await db.scalar(select(VacancyReport.id).where(VacancyReport.fingerprint == fingerprint,
        VacancyReport.created_at >= utc_now()-timedelta(days=30), VacancyReport.status != "rejected").limit(1)):
        raise HTTPException(409, "A similar vacancy has already been reported. Staff will review it.")
    r = VacancyReport(reporter_id=user.id, neighborhood_slug=payload.neighborhood_slug,
                      landmark=payload.landmark, bhk_type=payload.bhk_type.value,
                      fingerprint=fingerprint, photo=safe_photo(payload.photo_base64))
    db.add(r)
    try:
        await db.flush()
        audit(db, r, user, "submitted")
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409,"A similar vacancy is already awaiting review.")
    return report_out(r, user)


@router.get("/reports")
async def reports(response: Response, offset: int=Query(0, ge=0, le=10000),
                  user: User=Depends(get_current_user), db: AsyncSession=Depends(get_db)):
    private(response)
    q = select(VacancyReport)
    if user.role == UserRole.FIELD_AGENT:
        q = q.where(VacancyReport.assigned_agent_id == user.id)
    elif user.role != UserRole.ADMIN:
        q = q.where(or_(VacancyReport.reporter_id == user.id, VacancyReport.owner_id == user.id))
    rows = (await db.scalars(q.order_by(VacancyReport.created_at.desc(), VacancyReport.id).offset(offset).limit(31))).all()
    counts = dict((await db.execute(select(VacancyAbuse.report_id, func.count()).where(
        VacancyAbuse.report_id.in_([r.id for r in rows])).group_by(VacancyAbuse.report_id))).all())
    return {"items": [report_out(r,user,counts.get(r.id,0)) for r in rows[:30]], "has_more": len(rows)>30}


@router.get("/reports/{rid}/photo")
async def report_photo(rid: uuid.UUID, user: User=Depends(get_current_user), db: AsyncSession=Depends(get_db)):
    r = await db.get(VacancyReport, rid)
    if not r or not may_read(r,user):
        raise HTTPException(404, "Report not found.")
    photo = await db.scalar(select(VacancyReport.photo).where(VacancyReport.id == rid))
    if not photo:
        raise HTTPException(404, "No photo.")
    return Response(base64.b64decode(photo), media_type="image/jpeg", headers={"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"})


@router.patch("/reports/{rid}")
async def moderate(rid: uuid.UUID, payload: ReportAction, response: Response, user: User=Depends(staff), db: AsyncSession=Depends(get_db)):
    private(response)
    r=await locked_report(db,rid)
    if user.role != UserRole.ADMIN and r.assigned_agent_id != user.id:
        raise HTTPException(404, "Report not found.")
    if r.status in ("rejected","listed"):
        raise HTTPException(409,"Report is closed.")
    action=payload.action
    if action in ("assign","approve","reject") and user.role != UserRole.ADMIN:
        raise HTTPException(403,"Administrator review is required.")
    if action=="assign":
        agent=await db.get(User,payload.agent_id) if payload.agent_id else None
        if not agent or not agent.is_active or agent.role!=UserRole.FIELD_AGENT or r.status not in ("submitted","under_review","owner_contacted"):
            raise HTTPException(422,"Choose an active field agent for an open report.")
        r.assigned_agent_id=agent.id
        if r.status=="submitted": r.status="under_review"
    elif action=="review" and r.status=="submitted":
        r.status="under_review"
    elif action=="contacted" and r.status in ("under_review","owner_contacted") and not r.owner_consented_at:
        candidate=await db.get(User,payload.owner_id) if payload.owner_id else None
        if not candidate or candidate.role!=UserRole.LANDLORD or not candidate.is_active:
            raise HTTPException(422,"Select the actual contacted landlord account.")
        r.owner_id=candidate.id
        r.status="owner_contacted"
    elif action=="approve" and r.status=="owner_contacted" and r.owner_id and r.owner_consented_at:
        consent_owner=await db.get(User,r.owner_id)
        if not consent_owner or not consent_owner.is_active or consent_owner.role!=UserRole.LANDLORD:
            raise HTTPException(409,"Owner account is not eligible.")
        r.status="approved"
    elif action=="reject":
        r.status="rejected"
    elif action=="follow_up":
        if not payload.follow_up_at or not payload.follow_up_at.tzinfo or aware(payload.follow_up_at)<=utc_now():
            raise HTTPException(422,"Choose a future follow-up time.")
        r.follow_up_at=payload.follow_up_at
    else:
        raise HTTPException(409,"Invalid report transition or owner consent missing.")
    if payload.note is not None: r.review_note=payload.note
    audit(db,r,user,action)
    await db.commit()
    return report_out(r,user)


@router.post("/reports/{rid}/consent")
async def consent(rid: uuid.UUID, payload: ConsentInput, response: Response, user: User=Depends(require_roles(UserRole.LANDLORD)), db: AsyncSession=Depends(get_db)):
    private(response)
    await rate_limit(db,"vacancy-consent",str(user.id),10)
    r=await locked_report(db,rid)
    if r.status not in ("owner_contacted","approved") or r.owner_id!=user.id:
        raise HTTPException(404,"Report not available for owner consent.")
    # Only the landlord nominated by authorized staff may consent.
    if r.owner_consented_at is None:
        r.owner_consented_at=utc_now()
        audit(db,r,user,"owner_consent")
    await db.commit()
    return report_out(r,user)


@router.post("/reports/{rid}/attach")
async def attach(rid: uuid.UUID,payload: AttachInput,response: Response,user: User=Depends(require_roles(UserRole.LANDLORD)),db:AsyncSession=Depends(get_db)):
    private(response)
    r=await locked_report(db,rid)
    if r.owner_id!=user.id or not r.owner_consented_at or r.status not in ("approved","listed"):
        raise HTTPException(404,"Approved report not found.")
    if r.status=="listed":
        if r.property_id==payload.property_id: return report_out(r,user)
        raise HTTPException(409,"Report is already linked.")
    prop=await owned_property(db,payload.property_id,user)
    if prop.bhk_type.value!=r.bhk_type or prop.neighborhood.strip().casefold() not in locality_aliases(r.neighborhood_slug):
        raise HTTPException(422,"Published listing must match the report locality and category.")
    r.property_id=prop.id
    r.status="listed"
    audit(db,r,user,"linked_property")
    try: await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409,"Property already linked to a report.")
    return report_out(r,user)


@router.post("/reports/{rid}/abuse")
async def abuse(rid: uuid.UUID,payload: AbuseInput,response: Response,user: User=Depends(get_current_user),db:AsyncSession=Depends(get_db)):
    private(response)
    await rate_limit(db,"vacancy-abuse",str(user.id),5)
    r=await locked_report(db,rid)
    if not may_read(r,user): raise HTTPException(404,"Report not found.")
    if not await db.scalar(select(VacancyAbuse.id).where(VacancyAbuse.report_id==rid, VacancyAbuse.reporter_id==user.id)):
        db.add(VacancyAbuse(report_id=rid,reporter_id=user.id,reason=payload.reason))
        audit(db,r,user,"abuse_flagged")
    await db.commit()
    return {"ok":True}


@router.get("/reports/{rid}/audit")
async def report_audit(rid: uuid.UUID,response: Response,user: User=Depends(staff),db:AsyncSession=Depends(get_db)):
    private(response)
    r=await db.get(VacancyReport,rid)
    if not r or not may_read(r,user): raise HTTPException(404,"Report not found.")
    rows=(await db.scalars(select(VacancyAudit).where(VacancyAudit.report_id==rid).order_by(VacancyAudit.created_at.desc()).limit(100))).all()
    return [{"action":row.action,"created_at":aware(row.created_at)} for row in rows]
