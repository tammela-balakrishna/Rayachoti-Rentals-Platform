"""Add audit events to the caller's transaction. Never save request bodies or values."""
import uuid
from typing import Literal
from sqlalchemy.ext.asyncio import AsyncSession
from app.models.admin_audit import AdminAuditEvent
from app.models.user import User

AuditAction = Literal["user_created", "user_updated", "user_suspended", "verification_updated", "grievance_resolved"]
SAFE_FIELDS = frozenset({
    "name", "phone", "email", "role", "is_phone_verified", "preferred_lang",
    "is_active", "password", "new_password", "assigned_agent_id", "status",
    "visit_notes", "scheduled_at", "resolution",
})


def record_admin_event(db: AsyncSession, actor: User, target_id: uuid.UUID,
                       action: AuditAction, fields: set[str]) -> None:
    # Only field names from a fixed allowlist, never names, email values, tokens,
    # password hashes, grievance text, notes, or submitted credentials.
    db.add(AdminAuditEvent(actor_id=actor.id, actor_role=actor.role.value,
                           target_id=target_id, action=action,
                           fields=sorted(fields & SAFE_FIELDS)))
