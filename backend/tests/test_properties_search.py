"""Tests for Rayachoti multi-filter search, priority sorting, and contact reveal."""

from datetime import datetime, timedelta, timezone

from httpx import AsyncClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.property import (
    BHKType,
    FurnishingType,
    PlanTier,
    Property,
    TargetTenant,
)
from app.models.user import User, UserRole
from app.utils.security import hash_password


@pytest.mark.asyncio
async def test_multi_filter_search_and_plan_priority(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    landlord = User(
        name="Ramesh Reddy",
        phone="+919988776655",
        password_hash=hash_password("pass1234"),
        role=UserRole.LANDLORD,
        is_phone_verified=True,
    )
    db_session.add(landlord)
    await db_session.flush()

    now = datetime.now(timezone.utc)
    listings = [
        Property(
            owner_id=landlord.id,
            slug="free-2bhk-sn-colony",
            title="Free 2BHK in S.N. Colony",
            rent_amount=8000,
            security_deposit=16000,
            bhk_type=BHKType.TWO_BHK,
            target_tenant=TargetTenant.FAMILY,
            furnishing=FurnishingType.SEMI_FURNISHED,
            neighborhood="S.N. Colony",
            landmark="Near Park",
            full_address="S.N. Colony, Rayachoti",
            plan_tier=PlanTier.FREE,
            is_verified=False,
        ),
        Property(
            owner_id=landlord.id,
            slug="boost-2bhk-sn-colony",
            title="Boosted 2BHK near Bus Stand",
            rent_amount=9500,
            security_deposit=20000,
            bhk_type=BHKType.TWO_BHK,
            target_tenant=TargetTenant.FAMILY,
            furnishing=FurnishingType.SEMI_FURNISHED,
            neighborhood="S.N. Colony",
            landmark="Near Bus Stand",
            full_address="S.N. Colony, Rayachoti",
            plan_tier=PlanTier.BOOST,
            plan_expires_at=now + timedelta(days=20),
            is_verified=False,
        ),
        Property(
            owner_id=landlord.id,
            slug="assisted-2bhk-masapeta",
            title="Verified Assisted 2BHK in Masapeta",
            rent_amount=10500,
            security_deposit=21000,
            bhk_type=BHKType.TWO_BHK,
            target_tenant=TargetTenant.ANY,
            furnishing=FurnishingType.FULLY_FURNISHED,
            neighborhood="Masapeta",
            landmark="Near Ward Office",
            full_address="Masapeta, Rayachoti",
            plan_tier=PlanTier.ASSISTED,
            plan_expires_at=now + timedelta(days=30),
            is_verified=True,
        ),
        Property(
            owner_id=landlord.id,
            slug="expired-boost-shop-kothapeta",
            title="Expired Boost Commercial Shop",
            rent_amount=15000,
            security_deposit=30000,
            bhk_type=BHKType.SHOP,
            target_tenant=TargetTenant.ANY,
            furnishing=FurnishingType.UNFURNISHED,
            neighborhood="Kothapeta / Kothapalli",
            landmark="Main Bazar",
            full_address="Kothapeta, Rayachoti",
            plan_tier=PlanTier.BOOST,
            plan_expires_at=now - timedelta(days=1),
            is_verified=False,
        ),
    ]
    # Explicit confirmation is required for public discovery.
    for listing in listings:
        listing.availability_confirmed_at = now
        listing.availability_expires_at = now + timedelta(days=7)
    db_session.add_all(listings)
    await db_session.commit()

    # Priority ordering: Assisted -> active Boost -> Free / Expired Boost
    all_resp = await client.get("/api/v1/properties")
    assert all_resp.status_code == 200
    titles = [item["title"] for item in all_resp.json()["items"]]
    assert titles[0] == "Verified Assisted 2BHK in Masapeta"
    assert titles[1] == "Boosted 2BHK near Bus Stand"

    # Multi-filter: neighborhood + bhk_type + max_rent
    filtered = await client.get(
        "/api/v1/properties",
        params={
            "neighborhood": ["S.N. Colony", "Masapeta"],
            "bhk_type": "2BHK",
            "max_rent": 10000,
        },
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 2
    assert filtered.json()["items"][0]["title"] == "Boosted 2BHK near Bus Stand"

    # Verified only filter
    verified = await client.get(
        "/api/v1/properties", params={"verified_only": "true"}
    )
    assert verified.status_code == 200
    assert verified.json()["total"] == 1
    assert verified.json()["items"][0]["slug"] == "assisted-2bhk-masapeta"


@pytest.mark.asyncio
async def test_authenticated_contact_reveal_logs_lead(
    client: AsyncClient,
) -> None:
    # Create landlord & listing
    landlord_signup = await client.post(
        "/api/v1/auth/signup",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "name": "Owner Rao",
            "phone": "9848011223",
            "password": "password123",
            "role": "landlord",
        },
    )
    landlord_token = landlord_signup.json()["access_token"]

    prop_resp = await client.post(
        "/api/v1/properties",
        headers={"Authorization": f"Bearer {landlord_token}"},
        json={
            "title": "1BHK near RTC Bus Stand",
            "rent_amount": 5500,
            "security_deposit": 11000,
            "bhk_type": "1BHK",
            "target_tenant": "Students",
            "neighborhood": "RTC Bus Stand Area",
            "full_address": "Near Bus Stand, Rayachoti",
        },
    )
    prop_id = prop_resp.json()["id"]

    # Unauthenticated contact reveal must fail
    anon_reveal = await client.post(
        f"/api/v1/properties/{prop_id}/reveal-contact",
        json={"inquiry_type": "whatsapp"},
    )
    assert anon_reveal.status_code == 401

    # Tenant signs up & reveals contact
    tenant_signup = await client.post(
        "/api/v1/auth/signup",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "name": "Tenant Kumar",
            "phone": "9848099887",
            "password": "password123",
            "role": "tenant",
        },
    )
    tenant_token = tenant_signup.json()["access_token"]

    reveal = await client.post(
        f"/api/v1/properties/{prop_id}/reveal-contact",
        headers={"Authorization": f"Bearer {tenant_token}"},
        json={"inquiry_type": "whatsapp"},
    )
    assert reveal.status_code == 200
    assert reveal.json()["owner_phone"] == "+919848011223"
    assert reveal.json()["whatsapp_url"].startswith("https://wa.me/919848011223")

    # Owner dashboard reflects inquiry_count == 1
    my_listings = await client.get(
        "/api/v1/properties/me/listings",
        headers={"Authorization": f"Bearer {landlord_token}"},
    )
    assert my_listings.status_code == 200
    assert my_listings.json()[0]["inquiry_count"] == 1


@pytest.mark.asyncio
async def test_edit_property_details_images_and_local_upload(
    client: AsyncClient,
) -> None:
    from app.services.s3_service import LOCAL_UPLOAD_ROOT

    owner_resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "name": "Editor Owner",
            "phone": "9848055555",
            "password": "password123",
            "role": "landlord",
        },
    )
    token = owner_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    created = await client.post(
        "/api/v1/properties",
        headers=headers,
        json={
            "title": "Initial 2BHK in S.N. Colony",
            "description": "Initial description",
            "rent_amount": 8000,
            "security_deposit": 16000,
            "bhk_type": "2BHK",
            "target_tenant": "Family",
            "neighborhood": "S.N. Colony",
            "full_address": "Door 1-2, S.N. Colony, Rayachoti",
            "images": ["/demo/family-portion.jpg"],
        },
    )
    assert created.status_code == 201
    prop_id = created.json()["id"]

    # Local dev media upload works when S3 keys aren't configured
    upload_resp = await client.post(
        "/api/v1/media/upload-local",
        headers=headers,
        data={"media_type": "image"},
        files={"file": ("house.jpg", b"\xff\xd8\xff\xe0test-jpeg-bytes", "image/jpeg")},
    )
    assert upload_resp.status_code == 200
    uploaded_url = upload_resp.json()["public_url"]
    object_key = upload_resp.json()["object_key"]
    assert "/uploads/" in uploaded_url

    try:
        # Owner edits details, images order, amenities, and pauses/reactivates
        patch_resp = await client.patch(
            f"/api/v1/properties/{prop_id}",
            headers=headers,
            json={
                "title": "Updated 2BHK Near S.N. Colony Park",
                "description": "Freshly painted with inverter backup",
                "rent_amount": 9200,
                "neighborhood": "Bethal Colony",
                "images": [uploaded_url, "/demo/living-room-2bhk.jpg"],
                "amenities": {"water_24x7": True, "power_backup": True},
                "is_active": False,
            },
        )
        assert patch_resp.status_code == 200
        body = patch_resp.json()
        assert body["title"] == "Updated 2BHK Near S.N. Colony Park"
        assert body["rent_amount"] == 9200
        assert body["neighborhood"] == "Bethal Colony"
        assert body["images"] == [uploaded_url, "/demo/living-room-2bhk.jpg"]
        assert body["is_active"] is False

        # Owner listing endpoint returns full editable fields (description & full_address)
        mine = await client.get("/api/v1/properties/me/listings", headers=headers)
        assert mine.status_code == 200
        assert mine.json()[0]["description"] == "Freshly painted with inverter backup"
        assert mine.json()[0]["full_address"] == "Door 1-2, S.N. Colony, Rayachoti"
    finally:
        saved_file = LOCAL_UPLOAD_ROOT / object_key
        if saved_file.exists():
            saved_file.unlink()
