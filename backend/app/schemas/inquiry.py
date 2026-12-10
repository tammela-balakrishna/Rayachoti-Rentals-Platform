"""Pydantic schemas for Assisted Field Plan verification management."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.models.field_visit import FieldVerificationStatus


class FieldVerificationResponse(BaseModel):
    """Serialized field verification task for admin/field_agent console."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    property_id: uuid.UUID
    requested_by_id: uuid.UUID
    assigned_agent_id: uuid.UUID | None
    property_title: str | None = None
    property_neighborhood: str | None = None
    assigned_agent_name: str | None = None
    status: FieldVerificationStatus
    visit_notes: str | None
    scheduled_at: datetime | None
    completed_at: datetime | None
    created_at: datetime
    updated_at: datetime


class FieldVerificationUpdateRequest(BaseModel):
    """Update field visit assignment, notes, or verification decision."""

    status: FieldVerificationStatus
    assigned_agent_id: uuid.UUID | None = None
    visit_notes: str | None = Field(default=None, max_length=2000)
    scheduled_at: datetime | None = None
