"""Re-export Base and all ORM models for Alembic autogeneration."""

from app.database import Base
from app.models.field_visit import FieldVerification, FieldVerificationStatus
from app.models.inquiry import InquiryType, PropertyInquiry
from app.models.payment import Payment, PaymentStatus, PlanPurchaseTier
from app.models.property import (
    BHKType,
    FurnishingType,
    PlanTier,
    Property,
    TargetTenant,
)
from app.models.user import User, UserRole

__all__ = [
    "Base",
    "User",
    "UserRole",
    "Property",
    "BHKType",
    "TargetTenant",
    "FurnishingType",
    "PlanTier",
    "Payment",
    "PlanPurchaseTier",
    "PaymentStatus",
    "PropertyInquiry",
    "InquiryType",
    "FieldVerification",
    "FieldVerificationStatus",
]

from app.models.legal import LegalConsent, Grievance
from app.models.auth_attempt import AuthAttempt
from app.models.rental_requirement import RentalRequirement, RentalRequirementOffer
from app.models.saved_property import SavedProperty
from app.models.property_visit import PropertyVisitSlot, PropertyVisitBooking
from app.models.notification import ListingAlert, Notification, PushDevice
from app.models.property_lifecycle import PropertyLifecycleEvent, PropertyInterest

from app.models.market import PropertyQRDay, VacancyReport, VacancyAudit, VacancyAbuse

from app.models.market_intelligence import PropertyPassport, SearchTrend
from app.models.market_automation import DigestPreference, DigestIssue, DigestSeen
from app.models.market_intelligence import ProviderUsage

from app.models.admin_audit import AdminAuditEvent

from app.models.operations import ScheduledJobHealth


from app.models import rental_operations

from app.models.external_listing import ExternalListing
from app.models.property_import import PropertyImportBatch, PropertyImportKey
