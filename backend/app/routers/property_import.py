"""Admin bulk management for ordinary owner-listed properties."""
import asyncio
import csv
import hashlib
import io
import json
import re
import uuid
from datetime import datetime, timezone, timedelta
from typing import Literal
from urllib.parse import urlsplit

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import get_db
from app.models.property import Property, PlanTier, TargetTenant, FurnishingType
from app.models.property_import import PropertyImportBatch, PropertyImportKey
from app.models.user import User, UserRole
from app.models.admin_audit import AdminAuditEvent
from app.routers.legal import require_current_consent
from app.schemas.property import PropertyCreate, PropertyUpdate, RentalAvailabilityUpdate, PropertyDetailResponse
from app.services import property_service as svc
from app.services.cloudinary_service import verify_upload
from app.utils.deps import require_roles

router = APIRouter(prefix="/admin/properties", tags=["Admin property management"])
admin = require_roles(UserRole.ADMIN)
LIMIT = 100

class NativeCreate(PropertyCreate):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    # Unknown facts must be stored as NULL, rather than invented defaults.
    security_deposit: int | None = Field(default=None, ge=0, le=2000000)
    target_tenant: TargetTenant | None = None
    furnishing: FurnishingType | None = None
    full_address: str | None = Field(default=None, min_length=5, max_length=1000)

class NativeUpdate(PropertyUpdate):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

class ImportRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    format: Literal["csv", "json"]
    content: str = Field(min_length=1, max_length=300000)
    owner_id: uuid.UUID | None = None
    publish: bool = False
    confirm_authority: bool = False
    confirm_availability: bool = False

class BulkAction(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[uuid.UUID] = Field(min_length=1, max_length=LIMIT)
    action: Literal["edit", "publish", "unpublish"]
    changes: NativeUpdate | None = None
    confirm_authority: bool = False
    confirm_availability: bool = False

def parse_rows(data):
    try:
        if data.format == "json":
            rows = json.loads(data.content)
        else:
            reader = csv.DictReader(io.StringIO(data.content.lstrip("\ufeff")), strict=True)
            if not reader.fieldnames or len(set(reader.fieldnames)) != len(reader.fieldnames) or not set(reader.fieldnames) <= NativeCreate.model_fields.keys():
                raise ValueError("Invalid or repeated CSV headers; use the template.")
            rows = []
            for raw in reader:
                if None in raw or any(v is None for v in raw.values()):
                    raise ValueError("CSV columns do not match header.")
                row = {k: v for k, v in raw.items() if v.strip()}
                for k in ("images", "amenities"):
                    if k in row:
                        row[k] = json.loads(row[k])
                if row:
                    rows.append(row)
                if len(rows) > LIMIT:
                    raise ValueError("Maximum 100 properties per batch.")
        if not isinstance(rows, list) or not 1 <= len(rows) <= LIMIT:
            raise ValueError("Provide an array of 1–100 properties.")
    except (ValueError, csv.Error, TypeError) as exc:
        raise HTTPException(422, "Invalid CSV/JSON; use the supplied template and at most 100 rows.") from exc
    result = []
    errors = []
    for i, row in enumerate(rows, 1):
        try:
            item = NativeCreate.model_validate(row)
            svc.validate_media(PlanTier.FREE, item.images, item.video_url)
            today = svc.local_date(datetime.now(timezone.utc))
            if item.available_from and not today <= item.available_from <= today + timedelta(days=180):
                raise HTTPException(422, "Invalid move-in date.")
            result.append(item)
        except ValidationError as exc:
            errors.append(f"Row {i}: " + "; ".join(".".join(map(str,e["loc"]))+" "+e["msg"] for e in exc.errors(include_input=False, include_context=False)))
        except HTTPException as exc:
            errors.append(f"Row {i}: {exc.detail}")
    if errors:
        raise HTTPException(422, "\n".join(errors[:20]))
    return result

def fingerprint(owner_id, row):
    def norm(x):
        return " ".join((x or "").casefold().split())
    return hashlib.sha256(json.dumps([str(owner_id), norm(row.title), norm(row.neighborhood), norm(row.full_address), row.bhk_type.value], ensure_ascii=False).encode()).hexdigest()

def test_data(row):
    return row.title.strip().casefold().startswith("[test]")

async def get_owner(db, actor, owner_id):
    owner = await db.get(User, owner_id or actor.id)
    if not owner or not owner.is_active or not (owner.id == actor.id or owner.role == UserRole.LANDLORD):
        raise HTTPException(422, "Select an active landlord or your own administrator profile.")
    return owner

async def media_urls(urls, actor, owner, kind="image"):
    """Validate only first-party signed uploads; no fetching user-controlled URLs."""
    async def one(url):
        parts = urlsplit(url)
        prefix = f"/{settings.CLOUDINARY_CLOUD_NAME}/{kind}/upload/"
        match = re.fullmatch(r"(?:v[0-9]+/)?(.+)\.[a-zA-Z0-9]+", parts.path[len(prefix):]) if parts.path.startswith(prefix) else None
        if parts.scheme != "https" or parts.netloc != "res.cloudinary.com" or parts.query or parts.fragment or not match:
            raise HTTPException(422, "Use an actual property photo uploaded through the signed Cloudinary uploader.")
        for user in (actor, owner):
            if re.fullmatch(re.escape(f"{settings.CLOUDINARY_FOLDER}/{user.id}/{kind}/") + r"[a-f0-9]{32}", match.group(1)):
                result = await verify_upload(user.id, match.group(1), kind)
                return result["secure_url"]
        raise HTTPException(422, "Cloudinary asset is not owned by this administrator or property owner.")
    return await asyncio.gather(*(one(url) for url in urls)) if urls else []

async def existing_keys(db, owner):
    rows = (await db.scalars(select(Property).where(Property.owner_id == owner.id))).all()
    return {fingerprint(owner.id, row) for row in rows} | set((await db.scalars(select(PropertyImportKey.fingerprint).join(Property, Property.id == PropertyImportKey.property_id).where(Property.owner_id == owner.id))).all())

@router.get("/template")
async def template(format: Literal["csv", "json"] = "json", actor: User = Depends(admin)):
    example = NativeCreate(title="[TEST] Example property", rent_amount=6500, security_deposit=13000, bhk_type="2BHK", neighborhood="Kothapeta", full_address="TEST address - replace before publishing").model_dump(mode="json")
    if format == "json":
        content = json.dumps([example], indent=2)
    else:
        out = io.StringIO()
        writer = csv.DictWriter(out, fieldnames=list(NativeCreate.model_fields))
        writer.writeheader()
        writer.writerow({k: json.dumps(v) if isinstance(v,(list,dict)) else v for k,v in example.items()})
        content = out.getvalue()
    return {"content": content, "filename": f"property-template.{format}"}

@router.get("/owners")
async def owners(q: str = Query("", max_length=100), actor: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    stmt = select(User).where(User.role == UserRole.LANDLORD, User.is_active.is_(True))
    if q:
        stmt = stmt.where(User.name.ilike("%"+q+"%"))
    rows = (await db.scalars(stmt.order_by(User.name,User.id).limit(100))).all()
    return [{"id": x.id, "name": x.name, "has_contact": bool(x.phone)} for x in [actor,*rows]]

@router.get("")
async def listings(offset: int = Query(0, ge=0), actor: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(Property).options(selectinload(Property.owner)).order_by(Property.created_at.desc(),Property.id).offset(offset).limit(50))).all()
    return {"items": [PropertyDetailResponse.model_validate(row).model_copy(update={"availability_state":svc.availability_state(row)}) for row in rows], "total": await db.scalar(select(func.count(Property.id)))}

@router.get("/history")
async def history(offset: int = Query(0,ge=0), actor: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(PropertyImportBatch).order_by(PropertyImportBatch.created_at.desc()).offset(offset).limit(50))).all()
    return [{"id":r.id,"owner_id":r.owner_id,"actor_id":r.actor_id,"imported":r.imported,"skipped":r.skipped,"published":r.published,"created_at":r.created_at} for r in rows]

@router.post("/preview")
async def preview(data: ImportRequest, actor: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    owner = await get_owner(db,actor,data.owner_id)
    rows = parse_rows(data)
    seen = await existing_keys(db,owner)
    results=[]
    for row in rows:
        key=fingerprint(owner.id,row)
        results.append({"title":row.title,"duplicate":key in seen,"test":test_data(row)})
        seen.add(key)
    return {"rows":results,"owner":owner.name,"has_contact":bool(owner.phone)}

@router.post("/import", dependencies=[Depends(require_current_consent)])
async def import_properties(data: ImportRequest, actor: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    if not data.confirm_authority or (data.publish and not data.confirm_availability):
        raise HTTPException(422,"Confirm ownership or authority, actual photos and availability before publishing.")
    owner=await get_owner(db,actor,data.owner_id)
    rows=parse_rows(data)
    if data.publish and not owner.phone:
        raise HTTPException(422,"Add the managing owner’s real contact phone before publishing.")
    if data.publish and any(test_data(r) for r in rows):
        raise HTTPException(422,"[TEST] listings stay private. Use the original real property title and null for unknown details.")
    # Resolve media before taking the owner lock. Bound remote work per request.
    if sum(len(r.images) for r in rows)>30:
        raise HTTPException(422,"At most 30 uploaded photos per import; split the batch.")
    for row in rows:
        row.images=await media_urls(row.images,actor,owner)
    imported=skipped=0
    async with db.begin_nested():
        await db.execute(select(User.id).where(User.id==owner.id).with_for_update())
        seen=await existing_keys(db,owner)
        for row in rows:
            key=fingerprint(owner.id,row)
            if key in seen:
                skipped+=1
                continue
            prop=await svc.create_property(owner,row,db,active=data.publish,commit=False,actor=actor)
            db.add(PropertyImportKey(fingerprint=key,property_id=prop.id))
            seen.add(key)
            imported+=1
        batch=PropertyImportBatch(actor_id=actor.id,owner_id=owner.id,imported=imported,skipped=skipped,published=imported if data.publish else 0)
        db.add(batch)
        await db.flush()
        batch_id=batch.id
    await db.commit()
    return {"id":batch_id,"imported":imported,"skipped":skipped,"published":imported if data.publish else 0}

@router.post("/bulk", dependencies=[Depends(require_current_consent)])
async def bulk(data: BulkAction, actor: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    if not data.confirm_authority or (data.action=="publish" and not data.confirm_availability):
        raise HTTPException(422,"Confirm management authority, actual photos and current availability.")
    if data.action=="edit" and (not data.changes or not data.changes.model_fields_set or "is_active" in data.changes.model_fields_set):
        raise HTTPException(422,"Provide editable property fields; publish/unpublish separately.")
    if data.action!="edit" and data.changes is not None:
        raise HTTPException(422,"Changes only apply to edit.")
    ids=sorted(set(data.ids))
    if data.changes and ("images" in data.changes.model_fields_set or "video_url" in data.changes.model_fields_set) and len(ids)>5:
        raise HTTPException(422,"Edit media for at most five properties per request.")
    async with db.begin_nested():
        rows=(await db.scalars(select(Property).options(selectinload(Property.owner)).where(Property.id.in_(ids)).order_by(Property.id).with_for_update())).all()
        if len(rows)!=len(ids):
            raise HTTPException(404,"One or more properties no longer exist.")
        for row in rows:
            if data.action=="publish":
                if test_data(row) or not row.owner.phone or row.rental_status!="available":
                    raise HTTPException(422,"Test, contactless or unavailable properties cannot be published.")
                if row.owner.role!=UserRole.ADMIN and row.plan_tier==PlanTier.FREE:
                    await svc.check_free_quota(db,row.owner_id,row.id)
                today=svc.local_date(datetime.now(timezone.utc))
                date=row.available_from if row.available_from and row.available_from>today else None
                await svc.confirm_availability(row.id,actor,db,availability=RentalAvailabilityUpdate(status="upcoming" if date else "available",available_from=date),commit=False)
            else:
                changes=data.changes.model_copy(deep=True) if data.action=="edit" else PropertyUpdate(is_active=False)
                if data.action=="edit":
                    if "images" in changes.model_fields_set:
                        changes.images=await media_urls(changes.images,actor,row.owner)
                    if changes.video_url:
                        changes.video_url=(await media_urls([changes.video_url],actor,row.owner,"video"))[0]
                    if row.is_active and changes.title and test_data(changes):
                        raise HTTPException(422,"Test listings must remain private.")
                if data.action=="edit" and set(changes.model_fields_set) & {"title","neighborhood","full_address","bhk_type"}:
                    from types import SimpleNamespace
                    current = {name:getattr(row,name) for name in ("title","neighborhood","full_address","bhk_type")}
                    current.update({k:v for k,v in changes.model_dump(exclude_unset=True).items() if k in current})
                    candidate = SimpleNamespace(**current)
                    new_key = fingerprint(row.owner_id,candidate)
                    old_key = fingerprint(row.owner_id,row)
                    if new_key != old_key and new_key in await existing_keys(db,row.owner):
                        raise HTTPException(409,"Edit would duplicate an existing property.")
                    if new_key != old_key:
                        db.add(PropertyImportKey(fingerprint=new_key,property_id=row.id))
                await svc.update_property(row.id,changes,actor,db,commit=False)
            db.add(AdminAuditEvent(actor_id=actor.id,actor_role=actor.role.value,target_id=row.id,action="property_bulk_"+data.action,fields=list(data.changes.model_fields_set) if data.changes else []))
    await db.commit()
    return {"updated":len(ids)}
