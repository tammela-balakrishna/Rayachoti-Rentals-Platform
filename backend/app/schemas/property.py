"""Pydantic schemas for Rayachoti property CRUD, search, and contact reveals."""

from datetime import date, datetime
from typing import Literal
import uuid

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.models.inquiry import InquiryType
from app.models.property import BHKType, FurnishingType, PlanTier, TargetTenant


class NeighborhoodResponse(BaseModel):
    """Curated Rayachoti locality entry for dropdowns and SEO pages."""

    slug: str
    name_en: str
    name_te: str
    zone: str
    popular_landmarks: list[str]


class PropertyOwnerSummary(BaseModel):
    """Public owner info (phone withheld until authenticated reveal)."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    is_phone_verified: bool


class PropertyCreate(BaseModel):
    """Payload to publish a new rental listing."""

    title: str = Field(min_length=5, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    rent_amount: int = Field(gt=0, le=500000)
    security_deposit: int = Field(ge=0, le=2000000)
    bhk_type: BHKType
    target_tenant: TargetTenant = TargetTenant.ANY
    furnishing: FurnishingType = FurnishingType.UNFURNISHED
    neighborhood: str = Field(min_length=2, max_length=100)
    landmark: str | None = Field(default=None, max_length=160)
    full_address: str = Field(min_length=5, max_length=1000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    images: list[str] = Field(default_factory=list, max_length=20)
    video_url: str | None = Field(default=None, max_length=500)
    amenities: dict[str, bool] = Field(default_factory=dict)
    available_from: date | None = None


class PropertyUpdate(BaseModel):
    """Partial update payload for an existing property."""

    title: str | None = Field(default=None, min_length=5, max_length=180)
    description: str | None = Field(default=None, max_length=4000)
    rent_amount: int | None = Field(default=None, gt=0, le=500000)
    security_deposit: int | None = Field(default=None, ge=0, le=2000000)
    bhk_type: BHKType | None = None
    target_tenant: TargetTenant | None = None
    furnishing: FurnishingType | None = None
    neighborhood: str | None = Field(default=None, min_length=2, max_length=100)
    landmark: str | None = Field(default=None, max_length=160)
    full_address: str | None = Field(default=None, min_length=5, max_length=1000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    images: list[str] | None = Field(default=None, max_length=20)
    video_url: str | None = Field(default=None, max_length=500)
    amenities: dict[str, bool] | None = None
    is_active: bool | None = None

    @model_validator(mode="after")
    def reject_null_required_fields(self):
        for name in ("title","rent_amount","security_deposit","bhk_type","target_tenant","furnishing","neighborhood","full_address","images","amenities","is_active"):
            if name in self.model_fields_set and getattr(self,name) is None:
                raise ValueError(f"{name} cannot be null.")
        return self


class PropertySummary(BaseModel):
    """Card representation returned in multi-filter search results."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    owner_id: uuid.UUID
    slug: str
    title: str
    rent_amount: int
    security_deposit: int | None
    bhk_type: BHKType
    target_tenant: TargetTenant | None
    furnishing: FurnishingType | None
    neighborhood: str
    landmark: str | None
    images: list[str]
    video_url: str | None
    amenities: dict[str, bool]
    is_verified: bool
    plan_tier: PlanTier
    is_active: bool
    plan_expires_at: datetime | None
    view_count: int
    rental_status: Literal["available", "rented", "temporarily_unavailable"] = "available"
    available_from: date | None = None
    availability_state: Literal["available_now", "upcoming", "confirmation_pending", "rented", "unavailable"] = "confirmation_pending"
    availability_confirmed_at: datetime | None = None
    availability_expires_at: datetime | None = None
    created_at: datetime
    owner: PropertyOwnerSummary


class PropertyDetailResponse(PropertySummary):
    """Full SSR property detail payload."""

    description: str | None
    full_address: str | None
    latitude: float | None
    longitude: float | None
    updated_at: datetime


class PropertyListResponse(BaseModel):
    """Paginated search result envelope."""

    items: list[PropertySummary]
    total: int
    verified_total: int = 0
    page: int
    page_size: int
    total_pages: int


class PublicPropertyDetailResponse(PropertySummary):
    description: str | None
    updated_at: datetime


class OwnerPropertyStatsResponse(PropertyDetailResponse):
    """Owner dashboard property card including full editable fields and inquiry count."""

    inquiry_count: int = 0


class ContactRevealRequest(BaseModel):
    """Tenant contact-reveal / callback request payload."""

    inquiry_type: InquiryType = InquiryType.PHONE_REVEAL
    message: str | None = Field(default=None, max_length=500)


class ContactRevealResponse(BaseModel):
    """Revealed landlord contact details and WhatsApp deep link."""

    property_id: uuid.UUID
    owner_name: str
    owner_phone: str
    whatsapp_url: str
    inquiry_id: uuid.UUID


PropertySortBy = Literal["recommended", "rent_asc", "rent_desc", "newest", "move_in_asc", "confirmed_recently"]


class RentalAvailabilityUpdate(BaseModel):
    status: Literal["available", "upcoming", "rented", "temporarily_unavailable"]
    available_from: date | None = None
    renew_free: bool = False

    @model_validator(mode="after")
    def validate_date(self):
        if self.status not in ("available", "upcoming") and self.available_from is not None:
            raise ValueError("Move-in date is only supported for available or upcoming rentals.")
        if self.status == "upcoming" and self.available_from is None:
            raise ValueError("Expected availability date is required.")
        return self

