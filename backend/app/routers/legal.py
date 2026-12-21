import uuid
from typing import Literal
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db
from app.services.admin_audit import record_admin_event
from app.models.legal import LegalConsent, Grievance
from app.models.user import User, UserRole
from app.utils.deps import get_current_user, require_roles

router = APIRouter(prefix="/legal", tags=["Legal"])
VERSION = "2026-12-17.1"

class Acceptance(BaseModel):
    version: Literal["2026-12-17.1"]
    accepted: Literal[True]
    language: Literal["en", "te"]

class Complaint(BaseModel):
    category: Literal["fraud", "listing", "privacy", "payment", "refund", "other"]
    description: str = Field(min_length=10, max_length=4000)

class Resolution(BaseModel):
    status: Literal["in_review", "resolved", "closed"]
    resolution: str = Field(min_length=5, max_length=4000)

class GrievanceResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    category: str
    description: str
    status: str
    resolution: str | None
    created_at: datetime
    updated_at: datetime

@router.get("/version")
async def version():
    return {"version": VERSION, "revision_date": "2026-12-17"}

async def require_current_consent(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not await has_consent(db, user.id):
        raise HTTPException(428, "Accept the current legal policies before continuing.")

async def has_consent(db, user_id):
    return (await db.scalar(select(LegalConsent.id).where(LegalConsent.user_id == user_id, LegalConsent.version == VERSION))) is not None

@router.get("/consent")
async def consent(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    return {"version": VERSION, "accepted": await has_consent(db, user.id)}

@router.post("/consent")
async def accept(payload: Acceptance, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    if not await has_consent(db, user.id):
        db.add(LegalConsent(user_id=user.id, version=VERSION, language=payload.language))
        try:
            await db.commit()
        except IntegrityError:
            await db.rollback()
            if not await has_consent(db, user.id):
                raise
    return {"version": VERSION, "accepted": True}

@router.post("/grievances", response_model=GrievanceResponse, status_code=201)
async def submit(payload: Complaint, user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db)):
    item = Grievance(user_id=user.id, **payload.model_dump())
    db.add(item)
    await db.commit()
    await db.refresh(item)
    return item

@router.get("/grievances", response_model=list[GrievanceResponse])
async def mine(user: User = Depends(get_current_user), db: AsyncSession = Depends(get_db), offset: int = Query(0, ge=0)):
    return (await db.scalars(select(Grievance).where(Grievance.user_id == user.id).order_by(Grievance.created_at.desc()).offset(offset).limit(50))).all()

@router.get("/admin/grievances", response_model=list[GrievanceResponse])
async def all_grievances(user: User = Depends(require_roles(UserRole.ADMIN)), db: AsyncSession = Depends(get_db), offset: int = Query(0, ge=0)):
    return (await db.scalars(select(Grievance).order_by(Grievance.created_at.desc()).offset(offset).limit(50))).all()

@router.patch("/admin/grievances/{item_id}", response_model=GrievanceResponse)
async def resolve(item_id: uuid.UUID, payload: Resolution, user: User = Depends(require_roles(UserRole.ADMIN)), db: AsyncSession = Depends(get_db)):
    item = await db.get(Grievance, item_id, with_for_update=True)
    if item is None:
        raise HTTPException(404, "Grievance not found")
    item.status = payload.status
    item.resolution = payload.resolution
    record_admin_event(db, user, item.id, "grievance_resolved", {"status", "resolution"})
    await db.commit()
    await db.refresh(item)
    return item
