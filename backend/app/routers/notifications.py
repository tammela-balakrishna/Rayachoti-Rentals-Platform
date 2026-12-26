"""User-scoped in-app inbox and browser push consent."""
import uuid
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from pydantic import BaseModel, ConfigDict, Field, field_validator
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.config import settings
from app.constants import RAYACHOTI_NEIGHBORHOODS
from app.database import get_db
from app.models.base import utc_now
from app.models.notification import ListingAlert, Notification, PushDevice
from app.models.property import BHKType
from app.models.user import User, UserRole
from app.services.property_service import aware
from app.utils.deps import require_roles

router = APIRouter(prefix="/notifications", tags=["Notifications"])
participant = require_roles(UserRole.TENANT, UserRole.LANDLORD, UserRole.ADMIN)
tenant = require_roles(UserRole.TENANT)


class AlertInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool
    neighborhood_slug: str | None = None
    bhk_type: BHKType | None = None
    max_rent: int | None = Field(None, ge=1, le=500000, strict=True)

    @field_validator("neighborhood_slug")
    @classmethod
    def valid_slug(cls, value):
        if value is not None and value not in {a.slug for a in RAYACHOTI_NEIGHBORHOODS}:
            raise ValueError("Choose a Rayachoti locality.")
        return value


class DeviceInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    token: str = Field(min_length=20, max_length=512, pattern=r"^[A-Za-z0-9_:\-]+$")


def private(response):
    response.headers["Cache-Control"] = "private, no-store"


@router.get("")
async def inbox(response: Response, offset: int = Query(0, ge=0, le=10000),
                user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    stmt = select(Notification).where(Notification.user_id == user.id)
    rows = (await db.scalars(stmt.order_by(Notification.created_at.desc(), Notification.id).offset(offset).limit(21))).all()
    unread = await db.scalar(select(func.count()).select_from(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)))
    return {"unread": unread, "has_more": len(rows) > 20,
            "items": [{"id": n.id, "kind": n.kind, "path": n.path, "created_at": aware(n.created_at),
                       "read_at": aware(n.read_at)} for n in rows[:20]]}


@router.get("/unread-count")
async def unread_count(response: Response, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    count = await db.scalar(select(func.count()).select_from(Notification).where(
        Notification.user_id == user.id, Notification.read_at.is_(None)))
    return {"unread": count}


@router.post("/read-all")
async def read_all(response: Response, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    await db.execute(update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None)).values(read_at=utc_now()))
    await db.commit()
    return {"ok": True}


@router.post("/{nid}/read")
async def read_one(nid: uuid.UUID, response: Response, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    n = await db.scalar(select(Notification).where(Notification.id == nid, Notification.user_id == user.id))
    if not n:
        raise HTTPException(404, "Notification not found.")
    if n.read_at is None:
        n.read_at = utc_now()
    await db.commit()
    return {"ok": True}


@router.get("/preferences", response_model=AlertInput)
async def get_preferences(response: Response, user: User = Depends(tenant), db: AsyncSession = Depends(get_db)):
    private(response)
    p = await db.get(ListingAlert, user.id)
    return AlertInput(enabled=p.enabled, neighborhood_slug=p.neighborhood_slug, bhk_type=p.bhk_type, max_rent=p.max_rent) if p else AlertInput(enabled=False)


@router.put("/preferences", response_model=AlertInput)
async def set_preferences(payload: AlertInput, response: Response, user: User = Depends(tenant), db: AsyncSession = Depends(get_db)):
    private(response)
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    p = await db.get(ListingAlert, user.id)
    if p is None:
        p = ListingAlert(user_id=user.id)
        db.add(p)
    p.enabled, p.neighborhood_slug, p.bhk_type, p.max_rent = payload.enabled, payload.neighborhood_slug, payload.bhk_type, payload.max_rent
    await db.commit()
    return payload


@router.get("/push-status")
async def push_status(response: Response, user: User = Depends(participant)):
    private(response)
    return {"configured": bool(settings.FCM_ENABLED and (settings.FIREBASE_SERVICE_ACCOUNT_JSON or settings.GOOGLE_APPLICATION_CREDENTIALS))}


@router.put("/devices")
async def register_device(payload: DeviceInput, response: Response, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    if not settings.FCM_ENABLED or not (settings.FIREBASE_SERVICE_ACCOUNT_JSON or settings.GOOGLE_APPLICATION_CREDENTIALS):
        raise HTTPException(503, "Browser push is not configured.")
    await db.execute(select(User.id).where(User.id == user.id).with_for_update())
    existing = await db.get(PushDevice, payload.token)
    if existing and existing.user_id == user.id:
        return {"ok": True}
    count = await db.scalar(select(func.count()).select_from(PushDevice).where(PushDevice.user_id == user.id))
    if count >= 5:
        raise HTTPException(409, "Remove another browser registration first (maximum five devices).")
    if existing:
        # One browser installation can belong to only one active account.
        existing.user_id = user.id
        existing.created_at = utc_now()
    else:
        db.add(PushDevice(token=payload.token, user_id=user.id))
    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        raise HTTPException(409, "Device registration conflict. Retry.")
    return {"ok": True}


@router.delete("/devices")
async def unregister_device(payload: DeviceInput, response: Response, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    await db.execute(delete(PushDevice).where(PushDevice.user_id == user.id, PushDevice.token == payload.token))
    await db.commit()
    return {"ok": True}


@router.delete("/devices/all")
async def unregister_all(response: Response, user: User = Depends(participant), db: AsyncSession = Depends(get_db)):
    private(response)
    await db.execute(delete(PushDevice).where(PushDevice.user_id == user.id))
    await db.commit()
    return {"ok": True}

