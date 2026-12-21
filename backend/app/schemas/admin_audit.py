"""Read-only, bounded staff activity projection."""
import uuid
from datetime import datetime, timezone
from pydantic import BaseModel, ConfigDict, field_validator


class AdminAuditResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    actor_id: uuid.UUID
    actor_role: str
    target_id: uuid.UUID
    action: str
    fields: list[str]
    created_at: datetime

    @field_validator("created_at")
    @classmethod
    def timestamp_utc(cls, value: datetime) -> datetime:
        return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value
