"""Tenant-only Supabase onboarding during the staged authentication migration."""
import asyncio
from fastapi import HTTPException
from sqlalchemy import select, or_, func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole
from app.models.legal import LegalConsent
from app.schemas.user import SupabaseOnboardingRequest, UserLoginRequest
from app.services.supabase_auth import verify_supabase_user
from app.utils.security import verify_password


async def commit_profile(db, user):
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "Account conflict. Use existing account linking.") from exc
    await db.refresh(user)
    return user


async def onboard_tenant(token: str, payload: SupabaseOnboardingRequest, db: AsyncSession):
    identity, email = await verify_supabase_user(token)
    existing = (await db.execute(select(User).where(User.auth_user_id == identity))).scalar_one_or_none()
    if existing:
        if existing.role != UserRole.TENANT:
            raise HTTPException(403, "Tenant account required.")
        return existing
    conflict = (await db.execute(select(User.id).where(or_(
        User.phone == payload.phone, func.lower(User.email) == email
    )).limit(1))).scalar_one_or_none()
    if conflict:
        raise HTTPException(409, "Account conflict. Use existing account linking.")
    user = User(auth_user_id=identity, name=payload.name, phone=payload.phone,
                email=email, password_hash="!supabase-only", role=UserRole.TENANT,
                preferred_lang=payload.preferred_lang, is_phone_verified=False)
    db.add(user)
    try:
        await db.flush()
        db.add(LegalConsent(user_id=user.id, version=payload.legal_version,
                            language=payload.preferred_lang))
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "Account conflict. Use existing account linking.") from exc
    return await commit_profile(db, user)


async def link_tenant(token: str, payload: UserLoginRequest, db: AsyncSession):
    identity, email = await verify_supabase_user(token)
    user = (await db.execute(select(User).where(User.phone == payload.phone)
                             .with_for_update())).scalar_one_or_none()
    if not user or user.role != UserRole.TENANT or not await asyncio.to_thread(
        verify_password, payload.password, user.password_hash
    ):
        raise HTTPException(401, "Existing account credentials are invalid.")
    if user.auth_user_id not in (None, identity):
        raise HTTPException(409, "Account is already linked.")
    if user.email and user.email.lower() != email:
        raise HTTPException(409, "Verified email must match existing account.")
    user.auth_user_id = identity
    user.email = email
    return await commit_profile(db, user)
