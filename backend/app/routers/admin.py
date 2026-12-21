"""Admin user management & Bala Tech Field Agent verification routes."""

from datetime import datetime, timezone
import uuid

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.database import get_db
from app.services.operations import operations_snapshot
from app.models.admin_audit import AdminAuditEvent
from app.schemas.admin_audit import AdminAuditResponse
from app.services.admin_audit import AuditAction, record_admin_event
from app.services.property_lifecycle import record_lifecycle
from app.models.field_visit import FieldVerification, FieldVerificationStatus
from app.models.inquiry import PropertyInquiry
from app.models.property import Property
from app.models.user import User, UserRole
from app.schemas.inquiry import (
    FieldVerificationResponse,
    FieldVerificationUpdateRequest,
)
from app.schemas.user import (
    AdminOverviewResponse,
    AdminUserCreateRequest,
    AdminUserStatsResponse,
    AdminUserUpdateRequest,
    UserPublicResponse,
)
from app.utils.deps import require_roles
from app.utils.security import hash_password

router = APIRouter(prefix="/admin", tags=["Admin & Field Verification"])


def _serialize_verification(fv: FieldVerification) -> FieldVerificationResponse:
    """Map FieldVerification ORM instance with optional property/agent labels."""
    return FieldVerificationResponse(
        id=fv.id,
        property_id=fv.property_id,
        requested_by_id=fv.requested_by_id,
        assigned_agent_id=fv.assigned_agent_id,
        property_title=fv.property.title if fv.property else None,
        property_neighborhood=fv.property.neighborhood if fv.property else None,
        assigned_agent_name=fv.assigned_agent.name if fv.assigned_agent else None,
        status=fv.status,
        visit_notes=fv.visit_notes,
        scheduled_at=fv.scheduled_at,
        completed_at=fv.completed_at,
        created_at=fv.created_at,
        updated_at=fv.updated_at,
    )


async def _grouped_counts(
    db: AsyncSession, model_col, group_col, filter_cond=None
) -> dict[uuid.UUID, int]:
    """Return {uuid: count} lookup without Cartesian joins across unrelated tables."""
    stmt = select(group_col, func.count(model_col)).group_by(group_col)
    if filter_cond is not None:
        stmt = stmt.where(filter_cond)
    rows = (await db.execute(stmt)).all()
    return {key: int(cnt) for key, cnt in rows if key is not None}


@router.get(
    "/overview",
    response_model=AdminOverviewResponse,
    summary="Fetch platform-wide role, property, and verification metrics (Admin only)",
)
async def get_admin_overview(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AdminOverviewResponse:
    role_rows = (
        await db.execute(select(User.role, func.count(User.id)).group_by(User.role))
    ).all()
    role_counts = {role: int(cnt) for role, cnt in role_rows}

    total_properties = (
        await db.execute(select(func.count(Property.id)))
    ).scalar_one()
    verified_properties = (
        await db.execute(
            select(func.count(Property.id)).where(Property.is_verified.is_(True))
        )
    ).scalar_one()
    pending_verifications = (
        await db.execute(
            select(func.count(FieldVerification.id)).where(
                FieldVerification.status.in_(
                    [
                        FieldVerificationStatus.REQUESTED,
                        FieldVerificationStatus.ASSIGNED,
                        FieldVerificationStatus.VISITED,
                    ]
                )
            )
        )
    ).scalar_one()

    tenants = role_counts.get(UserRole.TENANT, 0)
    landlords = role_counts.get(UserRole.LANDLORD, 0)
    agents = role_counts.get(UserRole.FIELD_AGENT, 0)
    admins = role_counts.get(UserRole.ADMIN, 0)

    return AdminOverviewResponse(
        total_users=tenants + landlords + agents + admins,
        tenants_count=tenants,
        landlords_count=landlords,
        field_agents_count=agents,
        admins_count=admins,
        total_properties=int(total_properties),
        verified_properties=int(verified_properties),
        pending_verifications=int(pending_verifications),
    )


@router.get(
    "/users",
    response_model=list[AdminUserStatsResponse],
    summary="List and filter users (field assistants, owners, tenants, admins)",
)
async def list_users(
    role: UserRole | None = Query(default=None),
    q: str | None = Query(default=None, max_length=120),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> list[AdminUserStatsResponse]:
    stmt = select(User).order_by(User.created_at.desc())
    if role is not None:
        stmt = stmt.where(User.role == role)
    if q and q.strip():
        pattern = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                User.name.ilike(pattern),
                User.phone.ilike(pattern),
                User.email.ilike(pattern),
            )
        )

    users = (await db.execute(stmt)).scalars().all()
    prop_counts = await _grouped_counts(db, Property.id, Property.owner_id)
    inquiry_counts = await _grouped_counts(
        db, PropertyInquiry.id, PropertyInquiry.tenant_id
    )
    visit_counts = await _grouped_counts(
        db,
        FieldVerification.id,
        FieldVerification.assigned_agent_id,
    )

    results: list[AdminUserStatsResponse] = []
    for user in users:
        base = UserPublicResponse.model_validate(user).model_dump()
        base["property_count"] = prop_counts.get(user.id, 0)
        base["inquiry_count"] = inquiry_counts.get(user.id, 0)
        base["assigned_verification_count"] = visit_counts.get(user.id, 0)
        results.append(AdminUserStatsResponse(**base))
    return results


@router.post(
    "/users",
    response_model=AdminUserStatsResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a Field Assistant, Owner, Tenant, or Admin account",
)
async def create_user_by_admin(
    payload: AdminUserCreateRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AdminUserStatsResponse:
    if payload.role in (UserRole.ADMIN, UserRole.FIELD_AGENT) and not payload.email:
        raise HTTPException(422, "Staff accounts require a registered email for migration.")
    filters = [User.phone == payload.phone] if payload.phone else []
    if payload.email:
        filters.append(func.lower(User.email) == str(payload.email).lower())

    existing = (await db.execute(select(User).where(or_(*filters)).limit(1))).scalar_one_or_none()
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="A user with this phone number or email already exists.",
        )

    new_user = User(
        name=payload.name.strip(),
        phone=payload.phone,
        email=str(payload.email).lower() if payload.email else None,
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_phone_verified=payload.is_phone_verified,
        preferred_lang=payload.preferred_lang,
    )
    db.add(new_user)
    try:
        await db.flush()
        record_admin_event(db, current_user, new_user.id, "user_created", set(payload.model_fields_set))
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(409, "A user with this phone number or email already exists.") from exc
    await db.refresh(new_user)
    return AdminUserStatsResponse(**UserPublicResponse.model_validate(new_user).model_dump())


@router.patch(
    "/users/{user_id}",
    response_model=AdminUserStatsResponse,
    summary="Update a user's role, verification status, profile, or password",
)
async def update_user_by_admin(
    user_id: uuid.UUID,
    payload: AdminUserUpdateRequest,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> AdminUserStatsResponse:
    user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    if (
        user.id == current_user.id
        and payload.role is not None
        and payload.role != UserRole.ADMIN
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot remove your own admin role.",
        )

    updates = payload.model_dump(exclude_unset=True, exclude_none=True)
    if user.id == current_user.id and updates.get("is_active") is False:
        raise HTTPException(400, "You cannot suspend your own admin account.")
    if "email" in payload.model_fields_set and payload.email is None:
        updates["email"] = None
    if user.phone is None:
        if updates.get("role", user.role) != UserRole.ADMIN:
            raise HTTPException(422, "A mobile number is required before changing this account to a non-admin role.")
        if not updates.get("email", user.email):
            raise HTTPException(422, "Administrators without a mobile number require a registered email.")
        if updates.get("is_phone_verified"):
            raise HTTPException(422, "Cannot verify a missing mobile number.")
    if user.auth_user_id and (updates.get("new_password") or "email" in updates and updates["email"] != user.email):
        raise HTTPException(409, "Linked credentials must be changed through Supabase account recovery.")
    if "new_password" in updates:
        new_pw = updates.pop("new_password")
        if new_pw:
            user.password_hash = hash_password(new_pw)
    if "email" in updates:
        raw_email = updates.pop("email")
        normalized_email = str(raw_email).lower() if raw_email else None
        if normalized_email and normalized_email != user.email:
            dup = (
                await db.execute(
                    select(User).where(User.email == normalized_email, User.id != user.id)
                )
            ).scalar_one_or_none()
            if dup is not None:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Another user already uses this email.",
                )
        user.email = normalized_email
    if "name" in updates and updates["name"] is not None:
        updates["name"] = updates["name"].strip()

    was_active=user.is_active
    for field, value in updates.items():
        setattr(user, field, value)
    if was_active!=user.is_active:
        owned=(await db.scalars(select(Property).where(Property.owner_id==user.id).with_for_update())).all()
        for prop in owned:
            record_lifecycle(db,prop,current_user,"owner_restored" if user.is_active else "owner_suspended",user.is_active)

    record_admin_event(db, current_user, user.id, "user_updated", set(payload.model_fields_set))
    await db.commit()
    await db.refresh(user)

    prop_count = (
        await db.execute(
            select(func.count(Property.id)).where(Property.owner_id == user.id)
        )
    ).scalar_one()
    inquiry_count = (
        await db.execute(
            select(func.count(PropertyInquiry.id)).where(
                PropertyInquiry.tenant_id == user.id
            )
        )
    ).scalar_one()
    visit_count = (
        await db.execute(
            select(func.count(FieldVerification.id)).where(
                FieldVerification.assigned_agent_id == user.id
            )
        )
    ).scalar_one()

    data = UserPublicResponse.model_validate(user).model_dump()
    data["property_count"] = int(prop_count)
    data["inquiry_count"] = int(inquiry_count)
    data["assigned_verification_count"] = int(visit_count)
    return AdminUserStatsResponse(**data)


@router.delete(
    "/users/{user_id}",
    status_code=status.HTTP_200_OK,
    summary="Suspend a user account without deleting records (Admin only)",
)
async def delete_user_by_admin(
    user_id: uuid.UUID,
    current_user: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> dict[str, str]:
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot delete your own active admin account.",
        )

    user = (await db.execute(select(User).where(User.id == user_id).with_for_update())).scalar_one_or_none()
    if user is None:
        raise HTTPException(status_code=404, detail="User not found.")

    user.is_active = False
    owned=(await db.scalars(select(Property).where(Property.owner_id==user.id).with_for_update())).all()
    for prop in owned:
        record_lifecycle(db,prop,current_user,"owner_suspended",False)
    record_admin_event(db, current_user, user.id, "user_suspended", {"is_active"})
    await db.commit()
    return {"status": "suspended", "user_id": str(user_id)}


@router.get(
    "/verifications",
    response_model=list[FieldVerificationResponse],
    summary="List Assisted Field Plan verification requests",
)
async def list_verifications(
    status_filter: FieldVerificationStatus | None = Query(default=None, alias="status"),
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.FIELD_AGENT)
    ),
    db: AsyncSession = Depends(get_db),
) -> list[FieldVerificationResponse]:
    stmt = (
        select(FieldVerification)
        .options(
            selectinload(FieldVerification.property),
            selectinload(FieldVerification.assigned_agent),
        )
        .order_by(FieldVerification.created_at.desc())
    )
    if status_filter is not None:
        stmt = stmt.where(FieldVerification.status == status_filter)
    if current_user.role == UserRole.FIELD_AGENT:
        stmt = stmt.where(
            FieldVerification.assigned_agent_id == current_user.id
        )

    rows = (await db.execute(stmt)).scalars().all()
    return [_serialize_verification(item) for item in rows]


@router.patch(
    "/verifications/{verification_id}",
    response_model=FieldVerificationResponse,
    summary="Update field verification visit status, assign field assistant, or verify listing",
)
async def update_verification(
    verification_id: uuid.UUID,
    payload: FieldVerificationUpdateRequest,
    current_user: User = Depends(
        require_roles(UserRole.ADMIN, UserRole.FIELD_AGENT)
    ),
    db: AsyncSession = Depends(get_db),
) -> FieldVerificationResponse:
    stmt = (
        select(FieldVerification)
        .options(
            selectinload(FieldVerification.property),
            selectinload(FieldVerification.assigned_agent),
        )
        .where(FieldVerification.id == verification_id)
        .with_for_update()
    )
    verification = (await db.execute(stmt)).scalar_one_or_none()
    if verification is None:
        raise HTTPException(status_code=404, detail="Field verification task not found.")

    if current_user.role == UserRole.FIELD_AGENT:
        if verification.assigned_agent_id != current_user.id:
            raise HTTPException(403, "Only the assigned field agent may update this task.")
        if payload.assigned_agent_id is not None:
            raise HTTPException(403, "Only admins can assign verification tasks.")
        if payload.status != FieldVerificationStatus.VISITED or verification.status not in (FieldVerificationStatus.ASSIGNED, FieldVerificationStatus.VISITED):
            raise HTTPException(403, "Field agents may record visits; admins approve or reject verification.")

    verification.status = payload.status
    if payload.assigned_agent_id is not None:
        agent = (
            await db.execute(
                select(User).where(
                    User.id == payload.assigned_agent_id,
                    User.role.in_([UserRole.FIELD_AGENT, UserRole.ADMIN]),
                    User.is_active.is_(True),
                )
            )
        ).scalar_one_or_none()
        if agent is None:
            raise HTTPException(
                status_code=400,
                detail="Assigned user must be a Field Assistant or Admin.",
            )
        verification.assigned_agent_id = agent.id
    elif (
        verification.assigned_agent_id is None
        and current_user.role == UserRole.FIELD_AGENT
    ):
        verification.assigned_agent_id = current_user.id

    if payload.visit_notes is not None:
        verification.visit_notes = payload.visit_notes.strip()
    if payload.scheduled_at is not None:
        verification.scheduled_at = payload.scheduled_at

    prop = (
        await db.execute(
            select(Property).where(Property.id == verification.property_id)
        )
    ).scalar_one()

    if payload.status == FieldVerificationStatus.VERIFIED:
        prop.is_verified = True
        verification.completed_at = datetime.now(timezone.utc)
    elif payload.status == FieldVerificationStatus.REJECTED:
        prop.is_verified = False
        verification.completed_at = datetime.now(timezone.utc)

    record_lifecycle(db, prop, current_user, "inspection_updated", bool(await db.scalar(select(User.is_active).where(User.id==prop.owner_id))))
    record_admin_event(db, current_user, verification.id, "verification_updated", set(payload.model_fields_set))
    await db.commit()
    refreshed = (await db.execute(stmt)).scalar_one()
    return _serialize_verification(refreshed)


@router.get("/audit-events", response_model=list[AdminAuditResponse])
async def list_audit_events(
    action: AuditAction | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    before: datetime | None = Query(default=None),
    before_id: uuid.UUID | None = Query(default=None),
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """MFA-protected, keyset-paginated event history; no mutation endpoint."""
    if (before is None) != (before_id is None):
        raise HTTPException(422, "Supply both cursor fields.")
    if before is not None and before.tzinfo is None:
        raise HTTPException(422, "Cursor timestamp requires a timezone.")
    stmt = select(AdminAuditEvent)
    if action is not None:
        stmt = stmt.where(AdminAuditEvent.action == action)
    if before is not None:
        stmt = stmt.where(or_(AdminAuditEvent.created_at < before,
                             (AdminAuditEvent.created_at == before) & (AdminAuditEvent.id < before_id)))
    return (await db.scalars(stmt.order_by(AdminAuditEvent.created_at.desc(), AdminAuditEvent.id.desc()).limit(limit))).all()


@router.get("/operations")
async def get_operations_status(
    _: User = Depends(require_roles(UserRole.ADMIN)),
    db: AsyncSession = Depends(get_db),
):
    """Current database query latency, scheduler state and configuration only."""
    return await operations_snapshot(db)
