"""Admin-managed references, kept outside verified rental stock and booking workflows."""
import json
import re
import uuid
from pathlib import Path
from urllib.parse import urlsplit, unquote
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.config import settings
from app.models.external_listing import ExternalListing
from app.models.admin_audit import AdminAuditEvent
from app.models.user import User, UserRole
from app.services.cloudinary_service import verify_upload
from app.utils.deps import require_roles

router = APIRouter(tags=["Externally sourced rentals"])
admin = require_roles(UserRole.ADMIN)
PLATFORMS = {"OLX India": "olx.in", "Housing.com": "housing.com", "MagicBricks": "magicbricks.com", "99acres": "99acres.com"}
SEED = Path(__file__).resolve().parent.parent / "data" / "external_rentals_seed.json"


class ListingInput(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    source_platform: Literal["OLX India", "Housing.com", "MagicBricks", "99acres"]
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
            host = PLATFORMS[self.source_platform]
            url = urlsplit(self.source_url)
            if (url.scheme != "https" or url.hostname not in (host, "www."+host)
                    or url.username or url.password or url.port not in (None, 443)
                    or not url.path.strip("/")):
                raise ValueError("Use an HTTPS source listing URL on the selected platform.")
        if self.published and not (self.rights_confirmed and self.source_url):
            raise ValueError("Source URL and permission confirmation are required before publishing.")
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


async def validated_image(url, user):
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
    result = await verify_upload(user.id, match.group(1), "image")
    return result["secure_url"]


@router.get("/external-listings")
async def public_list(db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(ExternalListing).where(
        ExternalListing.published.is_(True), ExternalListing.rights_confirmed.is_(True),
        ExternalListing.source_url.is_not(None)).order_by(ExternalListing.monthly_rent_inr, ExternalListing.id).limit(100))).all()
    return {"items": [view(row) for row in rows]}


@router.get("/admin/external-listings")
async def admin_list(user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    rows = (await db.scalars(select(ExternalListing).order_by(ExternalListing.created_at, ExternalListing.id).limit(200))).all()
    return {"items": [view(row, True) for row in rows]}


@router.post("/admin/external-listings/import")
async def import_seed(user: User = Depends(admin), db: AsyncSession = Depends(get_db)):
    # Idempotent, atomic and non-destructive; existing admin edits always win.
    data = json.loads(SEED.read_text(encoding="utf8"))
    factory = pg_insert if db.get_bind().dialect.name == "postgresql" else sqlite_insert
    count = 0
    for item in data:
        key = "rayachoti-source-20261226-" + item["source_key"]
        fields = ListingInput.model_validate({k: v for k, v in item.items() if k != "source_key"})
        ident = uuid.uuid4()
        stmt = factory(ExternalListing).values(id=ident, manager_id=user.id, source_key=key, **fields.model_dump())
        result = await db.execute(stmt.on_conflict_do_nothing(index_elements=["source_key"]).returning(ExternalListing.id))
        if result.scalar_one_or_none():
            audit(db, user, ident, "external_listing_imported")
            count += 1
    await db.commit()
    return {"created": count, "skipped": len(data)-count}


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
