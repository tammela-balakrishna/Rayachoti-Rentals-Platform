"""Admin-managed references, kept outside verified rental stock and booking workflows."""
import asyncio
import re
import uuid
from urllib.parse import urlsplit, unquote
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.config import settings
from app.models.external_listing import ExternalListing
from app.models.admin_audit import AdminAuditEvent
from app.models.user import User, UserRole
from app.services.cloudinary_service import verify_upload
from app.services.external_bulk_import import BulkRequest, parse_rows, normalize, fingerprint, source_key
from app.utils.deps import require_roles

router = APIRouter(tags=["Externally sourced rentals"])
admin = require_roles(UserRole.ADMIN)
PLATFORMS = {"OLX India": "olx.in", "Housing.com": "housing.com", "MagicBricks": "magicbricks.com", "99acres": "99acres.com"}


class ListingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_platform: Literal["OLX India", "Housing.com", "MagicBricks", "99acres", "Admin collected"]
    locality: str = Field(min_length=2, max_length=100)
    configuration: str = Field(min_length=1, max_length=40)
    property_type: str | None = Field(default=None, max_length=40)
    furnishing: str | None = Field(default=None, max_length=40)
    bathrooms: int | None = Field(default=None, ge=0, le=30)
    area_sqft: int | None = Field(default=None, gt=0, le=100000)
    monthly_rent_inr: int = Field(gt=0, le=500000)
    deposit_inr: int | None = Field(default=None, ge=0, le=2000000)
    deposit_approximate: bool = False
    source_url: str | None = Field(default=None, max_length=1000)
    representative_image_url: str | None = Field(default=None, max_length=1000)
    rights_confirmed: bool = False
    published: bool = False

    @model_validator(mode="after")
    def validate_source(self):
        if self.source_url:
            host = PLATFORMS.get(self.source_platform)
            if not host:
                raise ValueError("Choose a supported source platform to include a source link.")
            url = urlsplit(self.source_url)
            if (url.scheme != "https" or url.hostname not in (host, "www."+host)
                    or url.username or url.password or url.port not in (None, 443)
                    or not url.path.strip("/")):
                raise ValueError("Use an HTTPS source listing URL on the selected platform.")
        if self.published and not self.rights_confirmed:
            raise ValueError("Permission to publish is required.")
        if self.deposit_approximate and self.deposit_inr is None:
            raise ValueError("Approximation requires a reported amount.")
        return self


PUBLIC_FIELDS = ("id", "source_platform", "source_url", "locality", "configuration", "property_type",
                 "furnishing", "bathrooms", "area_sqft", "monthly_rent_inr", "deposit_inr",
                 "deposit_approximate", "representative_image_url")


def view(row, private=False):
    fields = PUBLIC_FIELDS + (("source_key", "rights_confirmed", "published", "manager_id") if private else ())
    return {key: getattr(row, key) for key in fields}


def audit(db, user, row_id, action):
    db.add(AdminAuditEvent(actor_id=user.id, actor_role=user.role.value,
                           target_id=row_id, action=action, fields=[]))


def image_public_id(url, user):
    if not url:
        return None
    parts = urlsplit(url)
    prefix = f"/{settings.CLOUDINARY_CLOUD_NAME}/image/upload/"
    if parts.scheme != "https" or parts.netloc != "res.cloudinary.com" or not parts.path.startswith(prefix) or parts.query or parts.fragment:
        raise HTTPException(422, "Upload the representative photo through the admin photo uploader.")
    tail = unquote(parts.path[len(prefix):])
    match = re.fullmatch(r"(?:v[0-9]+/)?(.+)\.(jpg|png|webp)", tail)
    if not match:
        raise HTTPException(422, "Invalid image format.")
    expected_prefix = f"{settings.CLOUDINARY_FOLDER}/{user.id}/image/"
    if not re.fullmatch(re.escape(expected_prefix) + r"[a-f0-9]{32}", match.group(1)):
        raise HTTPException(422, "Invalid image ownership.")
    return match.group(1)


async def validated_image(url, user):
    public_id = image_public_id(url, user)
    if not public_id:
        return None
    result = await verify_upload(user.id, public_id, "image")
    return result["secure_url"]


@router.get("/external-listings")
async def public_list(db: AsyncSession = Depends(get_db), offset: int = Query(0, ge=0)):
    # Paging keeps the public feed usable with repeated bulk imports.
    rows = (await db.scalars(select(ExternalListing).where(
        ExternalListing.published.is_(True), ExternalListing.rights_confirmed.is_(True)).order_by(ExternalListing.monthly_rent_inr, ExternalListing.id).offset(offset).limit(100))).all()
    return {"items": [view(row) for row in rows]}


@router.get("/admin/external-listings")
async def admin_list(user: User = Depends(admin), db: AsyncSession = Depends(get_db),
                     offset: int = Query(0, ge=0), limit: int = Query(200, ge=1, le=200)):
    rows = (await db.scalars(select(ExternalListing).order_by(ExternalListing.created_at.desc(), ExternalListing.id.desc())
                            .offset(offset).limit(limit))).all()
    total = await db.scalar(select(func.count(ExternalListing.id)))
    return {"items": [view(row, True) for row in rows], "total": total}


BULK_AUDIT = "external_bulk_import"


async def prepare_bulk(payload, user, db):
    try:
        raw = parse_rows(payload)
    except ValueError as exc:
        raise HTTPException(422, str(exc)) from None
    if any(not 1 <= index <= len(raw) or len(url) > 1000 for index, url in payload.images.items()):
        raise HTTPException(422, "Invalid photo row or URL.")
    rows, ignored = [], set()
    for index, item in enumerate(raw, 1):
        row = {"row": index, "status": "invalid", "errors": [], "data": None}
        try:
            fields, external_id, extras = normalize(item, publish=payload.publish)
            ignored.update(extras)
            if index in payload.images:
                fields["representative_image_url"] = payload.images[index]
            fields = ListingInput.model_validate(fields).model_dump()
            image_public_id(fields["representative_image_url"], user)
            key = source_key(fields, external_id)
            row.update(status="valid", data=fields, key=key)
        except ValidationError as exc:
            row["errors"] = [f"{'.'.join(map(str, e['loc'])) or 'listing'}: {e['msg']}" for e in exc.errors(include_input=False, include_url=False)]
        except (ValueError, HTTPException) as exc:
            row["errors"] = [str(exc.detail) if isinstance(exc, HTTPException) else str(exc)]
        rows.append(row)
    valid = [row for row in rows if row["status"] == "valid"]
    if valid:
        keys = {row["key"] for row in valid}
        urls = {row["data"]["source_url"] for row in valid if row["data"]["source_url"]}
        localities = {row["data"]["locality"].lower() for row in valid}
        # Match legacy/manual duplicates too, without touching existing records.
        existing = (await db.scalars(select(ExternalListing).where(or_(
            ExternalListing.source_key.in_(keys),
            ExternalListing.source_url.in_(urls),
            func.lower(ExternalListing.locality).in_(localities),
        )))).all()
        seen_keys = {r.source_key for r in existing}
        seen_urls = {r.source_url for r in existing if r.source_url}
        seen_fields = {fingerprint(view(r)) for r in existing}
        for row in valid:
            fields = row["data"]
            url = fields["source_url"]
            fp = fingerprint(fields)
            if row["key"] in seen_keys or (url and url in seen_urls) or (not url and fp in seen_fields):
                row.update(status="duplicate", errors=["Existing or repeated listing; it will not be overwritten."])
            else:
                seen_keys.add(row["key"])
                if url:
                    seen_urls.add(url)
                seen_fields.add(fp)
    return rows, sorted(ignored)


def bulk_result(rows, ignored):
    return {
        "rows": [{k: v for k, v in row.items() if k != "key"} for row in rows],
        "valid": sum(row["status"] == "valid" for row in rows),
        "invalid": sum(row["status"] == "invalid" for row in rows),
        "duplicates": sum(row["status"] == "duplicate" for row in rows),
        "ignored_columns": ignored,
    }


@router.post("/admin/external-listings/bulk/preview")
async def bulk_preview(payload: BulkRequest, user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    rows, ignored = await prepare_bulk(payload, user, db)
    return bulk_result(rows, ignored)


@router.post("/admin/external-listings/bulk/import")
async def bulk_import(payload: BulkRequest, user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    rows, ignored = await prepare_bulk(payload, user, db)
    report = bulk_result(rows, ignored)
    # All-or-nothing for validation errors; duplicate rows are safely skipped.
    if report["invalid"]:
        raise HTTPException(422, "Correct all invalid rows before importing.")
    valid = [row for row in rows if row["status"] == "valid"]
    images = {row["data"]["representative_image_url"] for row in valid if row["data"]["representative_image_url"]}
    if len(images) > 15:
        raise HTTPException(422, "Use at most 15 different uploaded images per batch.")
    semaphore = asyncio.Semaphore(5)

    async def verify(url):
        async with semaphore:
            return url, await validated_image(url, user)

    try:
        verified = dict(await asyncio.wait_for(asyncio.gather(*(verify(url) for url in images)), timeout=12))
    except HTTPException as exc:
        raise HTTPException(422, "An uploaded image could not be verified. Check the photo fields.") from exc
    except Exception as exc:
        raise HTTPException(503, "Photo verification is temporarily unavailable. No listings were imported.") from exc
    factory = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    count = 0
    for row in valid:
        fields = dict(row["data"])
        if fields["representative_image_url"]:
            fields["representative_image_url"] = verified[fields["representative_image_url"]]
        ident = uuid.uuid4()
        stmt = factory(ExternalListing).values(id=ident, manager_id=user.id, source_key=row["key"], **fields)
        result = await db.execute(stmt.on_conflict_do_nothing(index_elements=["source_key"]).returning(ExternalListing.id))
        if result.scalar_one_or_none():
            audit(db, user, ident, "external_listing_published" if payload.publish else "external_listing_imported")
            count += 1
    skipped = len(rows) - count
    batch_id = uuid.uuid4()
    db.add(AdminAuditEvent(actor_id=user.id, actor_role=user.role.value, target_id=batch_id,
                           action=BULK_AUDIT, fields=[str(len(rows)), str(count), str(skipped), str(count if payload.publish else 0)]))
    await db.commit()
    return {"batch_id": batch_id, "created": count, "skipped": skipped, "published": count if payload.publish else 0}


@router.get("/admin/external-listings/bulk/history")
async def bulk_history(user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    events = (await db.scalars(select(AdminAuditEvent).where(AdminAuditEvent.action == BULK_AUDIT)
                              .order_by(AdminAuditEvent.created_at.desc(), AdminAuditEvent.id.desc()).limit(50))).all()
    return {"items": [{"batch_id": e.target_id, "created_at": e.created_at, "actor_id": e.actor_id,
                       "total": int(e.fields[0]), "created": int(e.fields[1]), "skipped": int(e.fields[2]), "published": int(e.fields[3]) if len(e.fields) > 3 else 0}
                      for e in events]}


class BulkPublishRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ids: list[uuid.UUID] = Field(min_length=1, max_length=100)
    publish: bool
    confirm_rights: bool = False

    @model_validator(mode="after")
    def check_permission(self):
        if self.publish and not self.confirm_rights:
            raise ValueError("Confirm permission to publish the selected references.")
        return self


@router.post("/admin/external-listings/bulk/publish")
async def bulk_publish(payload: BulkPublishRequest, user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    ids = set(payload.ids)
    rows = (await db.scalars(select(ExternalListing).where(ExternalListing.id.in_(ids))
                              .order_by(ExternalListing.id).with_for_update())).all()
    if len(rows) != len(ids):
        raise HTTPException(404, "One or more selected references no longer exist.")
    count = 0
    for row in rows:
        if row.published != payload.publish:
            row.published = payload.publish
            if payload.publish:
                row.rights_confirmed = True
            audit(db, user, row.id, "external_listing_published" if payload.publish else "external_listing_unpublished")
            count += 1
    await db.commit()
    return {"updated": count, "published": payload.publish}


@router.post("/admin/external-listings", status_code=201)
async def create_listing(payload: ListingInput, user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    fields = payload.model_dump()
    fields["representative_image_url"] = await validated_image(payload.representative_image_url, user)
    row = ExternalListing(manager_id=user.id, source_key="manual-"+uuid.uuid4().hex, **fields)
    db.add(row)
    await db.flush()
    audit(db, user, row.id, "external_listing_created")
    await db.commit()
    return view(row, True)


@router.put("/admin/external-listings/{ident}")
async def edit_listing(ident: uuid.UUID, payload: ListingInput, user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    row = await db.scalar(select(ExternalListing).where(ExternalListing.id == ident).with_for_update())
    if row is None:
        raise HTTPException(404, "Listing not found.")
    fields = payload.model_dump()
    if payload.representative_image_url != row.representative_image_url:
        fields["representative_image_url"] = await validated_image(payload.representative_image_url, user)
    for key, value in fields.items():
        setattr(row, key, value)
    audit(db, user, row.id, "external_listing_updated")
    await db.commit()
    return view(row, True)
