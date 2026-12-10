"""Idempotent dummy data seeder for Rayachoti Rentals Platform."""

import asyncio
from datetime import datetime, timedelta, timezone

from sqlalchemy import select

from app.config import settings
from app.database import AsyncSessionLocal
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
from app.utils.security import hash_password

DEMO_PASSWORD = "Demo@1234"


async def _get_or_create_user(
    session,
    *,
    name: str,
    phone: str,
    email: str | None,
    role: UserRole,
    preferred_lang: str = "en",
) -> User:
    existing = (
        await session.execute(select(User).where(User.phone == phone))
    ).scalar_one_or_none()
    if existing is not None:
        return existing

    user = User(
        name=name,
        phone=phone,
        email=email,
        password_hash=hash_password(DEMO_PASSWORD),
        role=role,
        is_phone_verified=True,
        preferred_lang=preferred_lang,
    )
    session.add(user)
    await session.flush()
    return user


async def seed_demo_data() -> None:
    """Populate realistic Rayachoti rental listings, users, payments, and verifications."""
    now = datetime.now(timezone.utc)

    async with AsyncSessionLocal() as session:
        landlord_1 = await _get_or_create_user(
            session,
            name="Venkatesh Reddy",
            phone="+919848010001",
            email="venkatesh.owner@rayachotirentals.in",
            role=UserRole.LANDLORD,
            preferred_lang="te",
        )
        landlord_2 = await _get_or_create_user(
            session,
            name="Lakshmi Narayana",
            phone="+919848010002",
            email="lakshmi.owner@rayachotirentals.in",
            role=UserRole.LANDLORD,
            preferred_lang="en",
        )
        tenant = await _get_or_create_user(
            session,
            name="Kiran Kumar",
            phone="+919848020001",
            email="kiran.tenant@rayachotirentals.in",
            role=UserRole.TENANT,
        )
        field_agent = await _get_or_create_user(
            session,
            name="Bala Field Executive",
            phone="+919848099999",
            email="field@balatech.in",
            role=UserRole.FIELD_AGENT,
        )
        await _get_or_create_user(
            session,
            name="Bala Tech Admin",
            phone="+919848000000",
            email="admin@balatech.in",
            role=UserRole.ADMIN,
        )

        sample_properties = [
            {
                "owner": landlord_1,
                "slug": "assisted-3bhk-independent-house-sn-colony-demo01",
                "title": "Spacious 3BHK Independent House Near S.N. Colony Secretariat",
                "description": (
                    "Well-ventilated ground floor independent house ideal for government "
                    "employees and families. Dedicated borewell water, car parking, and "
                    "peaceful residential street 5 minutes from RTC Bus Stand."
                ),
                "rent_amount": 13500,
                "security_deposit": 27000,
                "bhk_type": BHKType.THREE_BHK,
                "target_tenant": TargetTenant.FAMILY,
                "furnishing": FurnishingType.SEMI_FURNISHED,
                "neighborhood": "S.N. Colony",
                "landmark": "Near S.N. Colony Secretariat",
                "full_address": "Door 12-45, 2nd Cross, S.N. Colony, Rayachoti - 516269",
                "images": ["/demo/independent-house.jpg", "/demo/living-room-2bhk.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": True,
                    "power_backup": True,
                    "cctv": True,
                },
                "is_verified": True,
                "plan_tier": PlanTier.ASSISTED,
                "plan_expires_at": now + timedelta(days=40),
                "view_count": 48,
                "verification_status": FieldVerificationStatus.VERIFIED,
            },
            {
                "owner": landlord_2,
                "slug": "assisted-2bhk-portion-bethal-colony-demo02",
                "title": "Bala Tech Verified 2BHK Family Portion in Bethal Colony",
                "description": (
                    "Newly painted 2BHK first-floor portion with modular cupboards, "
                    "ceiling fans, and inverter wiring near Community Health Centre."
                ),
                "rent_amount": 11000,
                "security_deposit": 22000,
                "bhk_type": BHKType.TWO_BHK,
                "target_tenant": TargetTenant.FAMILY,
                "furnishing": FurnishingType.FULLY_FURNISHED,
                "neighborhood": "Bethal Colony",
                "landmark": "Near Community Health Centre",
                "full_address": "Plot 8, Bethal Colony Main Road, Rayachoti - 516269",
                "images": ["/demo/living-room-2bhk.jpg", "/demo/family-portion.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": False,
                    "power_backup": True,
                    "cctv": False,
                },
                "is_verified": True,
                "plan_tier": PlanTier.ASSISTED,
                "plan_expires_at": now + timedelta(days=35),
                "view_count": 31,
                "verification_status": FieldVerificationStatus.VERIFIED,
            },
            {
                "owner": landlord_1,
                "slug": "assisted-commercial-building-kadapa-road-demo03",
                "title": "2,000 Sq.Ft Commercial Office / Showroom on Kadapa Road",
                "description": (
                    "Main highway facing commercial floor suitable for clinics, banks, "
                    "coaching institutes, or IT offices near Annamayya Collectorate route."
                ),
                "rent_amount": 28000,
                "security_deposit": 75000,
                "bhk_type": BHKType.COMMERCIAL,
                "target_tenant": TargetTenant.ANY,
                "furnishing": FurnishingType.UNFURNISHED,
                "neighborhood": "Kadapa Road",
                "landmark": "Annamayya Collectorate Route",
                "full_address": "1st Floor, Sai Towers, Kadapa Road, Rayachoti - 516269",
                "images": ["/demo/commercial-shop.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": True,
                    "power_backup": True,
                    "cctv": True,
                },
                "is_verified": False,
                "plan_tier": PlanTier.ASSISTED,
                "plan_expires_at": now + timedelta(days=44),
                "view_count": 19,
                "verification_status": FieldVerificationStatus.REQUESTED,
            },
            {
                "owner": landlord_2,
                "slug": "boost-2bhk-flat-rtc-bus-stand-demo04",
                "title": "Modern 2BHK Flat Opp. APSRTC Bus Stand Area",
                "description": (
                    "Walkable distance to APSRTC Bus Stand, schools, and Main Bazar. "
                    "24x7 municipal + borewell water and covered two-wheeler parking."
                ),
                "rent_amount": 9500,
                "security_deposit": 20000,
                "bhk_type": BHKType.TWO_BHK,
                "target_tenant": TargetTenant.ANY,
                "furnishing": FurnishingType.SEMI_FURNISHED,
                "neighborhood": "RTC Bus Stand Area",
                "landmark": "Opp. APSRTC Bus Stand",
                "full_address": "Flat 202, Sri Nilayam, RTC Bus Stand Area, Rayachoti",
                "images": ["/demo/apartment-exterior.jpg", "/demo/living-room-2bhk.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": False,
                    "power_backup": False,
                    "cctv": True,
                },
                "is_verified": False,
                "plan_tier": PlanTier.BOOST,
                "plan_expires_at": now + timedelta(days=25),
                "view_count": 26,
            },
            {
                "owner": landlord_1,
                "slug": "boost-ground-floor-shop-kothapeta-demo05",
                "title": "Prime Ground Floor Shutter Shop in Kothapeta Market Area",
                "description": (
                    "High footfall retail shop near Ramalayam and Kothapeta market. "
                    "Ideal for medical store, mobile center, or grocery outlet."
                ),
                "rent_amount": 16000,
                "security_deposit": 45000,
                "bhk_type": BHKType.SHOP,
                "target_tenant": TargetTenant.ANY,
                "furnishing": FurnishingType.UNFURNISHED,
                "neighborhood": "Kothapeta / Kothapalli",
                "landmark": "Near Ramalayam",
                "full_address": "Shop 3, Kothapeta Main Bazar, Rayachoti - 516269",
                "images": ["/demo/commercial-shop.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": False,
                    "power_backup": True,
                    "cctv": False,
                },
                "is_verified": False,
                "plan_tier": PlanTier.BOOST,
                "plan_expires_at": now + timedelta(days=22),
                "view_count": 22,
            },
            {
                "owner": landlord_2,
                "slug": "boost-1bhk-students-masapeta-demo06",
                "title": "Clean 1BHK Portion for Students & Bachelors in Masapeta",
                "description": (
                    "Quiet independent 1BHK near Masapeta Ward Secretariat with "
                    "attached western bathroom and balcony."
                ),
                "rent_amount": 5500,
                "security_deposit": 10000,
                "bhk_type": BHKType.ONE_BHK,
                "target_tenant": TargetTenant.STUDENTS,
                "furnishing": FurnishingType.SEMI_FURNISHED,
                "neighborhood": "Masapeta",
                "landmark": "Masapeta Ward Secretariat",
                "full_address": "Door 7-18, Masapeta, Rayachoti - 516269",
                "images": ["/demo/family-portion.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": False,
                    "power_backup": False,
                    "cctv": False,
                },
                "is_verified": False,
                "plan_tier": PlanTier.BOOST,
                "plan_expires_at": now + timedelta(days=18),
                "view_count": 17,
            },
            {
                "owner": landlord_1,
                "slug": "boost-4bhk-villa-madanapalle-road-demo07",
                "title": "4BHK+ Independent Villa on Madanapalle Road",
                "description": (
                    "Spacious two-level home for joint families near colleges on "
                    "Madanapalle highway with private compound and 2-car parking."
                ),
                "rent_amount": 22000,
                "security_deposit": 50000,
                "bhk_type": BHKType.FOUR_BHK_PLUS,
                "target_tenant": TargetTenant.FAMILY,
                "furnishing": FurnishingType.FULLY_FURNISHED,
                "neighborhood": "Madanapalle Road",
                "landmark": "Madanapalle Highway",
                "full_address": "Plot 19, Green Park Enclave, Madanapalle Road, Rayachoti",
                "images": ["/demo/independent-house.jpg", "/demo/living-room-2bhk.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": True,
                    "power_backup": True,
                    "cctv": True,
                },
                "is_verified": False,
                "plan_tier": PlanTier.BOOST,
                "plan_expires_at": now + timedelta(days=27),
                "view_count": 14,
            },
            {
                "owner": landlord_1,
                "slug": "free-2bhk-budget-house-reddies-colony-demo08",
                "title": "2BHK Budget Family House in Reddies Colony",
                "description": (
                    "Affordable 2BHK ground floor portion close to schools and "
                    "daily vegetable market in Reddies Colony."
                ),
                "rent_amount": 7500,
                "security_deposit": 15000,
                "bhk_type": BHKType.TWO_BHK,
                "target_tenant": TargetTenant.FAMILY,
                "furnishing": FurnishingType.UNFURNISHED,
                "neighborhood": "Reddies Colony",
                "landmark": "Near High School",
                "full_address": "Reddies Colony 3rd Line, Rayachoti - 516269",
                "images": ["/demo/family-portion.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": False,
                    "power_backup": False,
                    "cctv": False,
                },
                "is_verified": False,
                "plan_tier": PlanTier.FREE,
                "plan_expires_at": None,
                "view_count": 11,
            },
            {
                "owner": landlord_2,
                "slug": "free-1bhk-bachelors-mahaboob-nagar-demo09",
                "title": "1BHK Room for Working Bachelors in Mahaboob Nagar",
                "description": (
                    "Neat single bedroom portion with separate entrance near "
                    "Mahaboob Basha Street."
                ),
                "rent_amount": 5000,
                "security_deposit": 10000,
                "bhk_type": BHKType.ONE_BHK,
                "target_tenant": TargetTenant.BACHELORS,
                "furnishing": FurnishingType.UNFURNISHED,
                "neighborhood": "Mahaboob Nagar",
                "landmark": "Mahaboob Basha Street",
                "full_address": "Mahaboob Nagar, Rayachoti - 516269",
                "images": ["/demo/apartment-exterior.jpg"],
                "amenities": {
                    "water_24x7": True,
                    "bike_parking": True,
                    "car_parking": False,
                    "power_backup": False,
                    "cctv": False,
                },
                "is_verified": False,
                "plan_tier": PlanTier.FREE,
                "plan_expires_at": None,
                "view_count": 9,
            },
        ]

        inserted_count = 0
        for idx, item in enumerate(sample_properties, start=1):
            existing = (
                await session.execute(
                    select(Property).where(Property.slug == item["slug"])
                )
            ).scalar_one_or_none()
            if existing is not None:
                existing.images = item["images"]
                continue

            prop = Property(
                owner_id=item["owner"].id,
                slug=item["slug"],
                title=item["title"],
                description=item["description"],
                rent_amount=item["rent_amount"],
                security_deposit=item["security_deposit"],
                bhk_type=item["bhk_type"],
                target_tenant=item["target_tenant"],
                furnishing=item["furnishing"],
                neighborhood=item["neighborhood"],
                landmark=item["landmark"],
                full_address=item["full_address"],
                images=item["images"],
                amenities=item["amenities"],
                is_verified=item["is_verified"],
                plan_tier=item["plan_tier"],
                plan_expires_at=item["plan_expires_at"],
                view_count=item["view_count"],
                is_active=True,
            )
            session.add(prop)
            await session.flush()
            inserted_count += 1

            # Create sample Razorpay ledger record for paid plans
            if item["plan_tier"] in {PlanTier.BOOST, PlanTier.ASSISTED}:
                is_assisted = item["plan_tier"] == PlanTier.ASSISTED
                session.add(
                    Payment(
                        property_id=prop.id,
                        user_id=item["owner"].id,
                        razorpay_order_id=f"order_demo_{idx:03d}",
                        razorpay_payment_id=f"pay_demo_{idx:03d}",
                        amount=(
                            settings.ASSISTED_PLAN_PRICE_PAISE
                            if is_assisted
                            else settings.BOOST_PLAN_PRICE_PAISE
                        ),
                        plan_purchased=(
                            PlanPurchaseTier.ASSISTED
                            if is_assisted
                            else PlanPurchaseTier.BOOST
                        ),
                        plan_duration_days=(
                            settings.ASSISTED_PLAN_DURATION_DAYS
                            if is_assisted
                            else settings.BOOST_PLAN_DURATION_DAYS
                        ),
                        status=PaymentStatus.COMPLETED,
                        paid_at=now - timedelta(days=2),
                    )
                )

            # Create sample FieldVerification entries for Assisted properties
            ver_status = item.get("verification_status")
            if ver_status is not None:
                session.add(
                    FieldVerification(
                        property_id=prop.id,
                        requested_by_id=item["owner"].id,
                        assigned_agent_id=(
                            field_agent.id
                            if ver_status == FieldVerificationStatus.VERIFIED
                            else None
                        ),
                        status=ver_status,
                        visit_notes=(
                            "On-site verification completed in Rayachoti."
                            if ver_status == FieldVerificationStatus.VERIFIED
                            else None
                        ),
                        completed_at=(
                            now - timedelta(days=1)
                            if ver_status == FieldVerificationStatus.VERIFIED
                            else None
                        ),
                    )
                )

            # Add one sample tenant inquiry on the first listing
            if idx == 1:
                session.add(
                    PropertyInquiry(
                        property_id=prop.id,
                        tenant_id=tenant.id,
                        inquiry_type=InquiryType.WHATSAPP,
                        message="Interested in visiting this weekend.",
                    )
                )

        await session.commit()
        print(f"Seed complete. Inserted {inserted_count} demo property listing(s).")


if __name__ == "__main__":
    asyncio.run(seed_demo_data())
