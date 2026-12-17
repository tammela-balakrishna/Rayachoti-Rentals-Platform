"""Tests for phone-first auth, OTP flow, and Free-plan anti-spam quota."""

from httpx import AsyncClient
import pytest


@pytest.mark.asyncio
async def test_signup_login_and_me(client: AsyncClient) -> None:
    signup_resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "name": "Bala Landlord",
            "phone": "9876543210",
            "password": "securepassword123",
            "role": "landlord",
            "preferred_lang": "te",
        },
    )
    assert signup_resp.status_code == 201, signup_resp.text
    data = signup_resp.json()
    assert data["user"]["phone"] == "+919876543210"
    assert data["user"]["role"] == "landlord"
    assert data["access_token"]

    # Duplicate phone should fail with 409
    dup_resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "name": "Duplicate",
            "phone": "+91 9876543210",
            "password": "securepassword123",
            "role": "tenant",
        },
    )
    assert dup_resp.status_code == 409

    login_resp = await client.post(
        "/api/v1/auth/login",
        json={"phone": "9876543210", "password": "securepassword123"},
    )
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]

    me_resp = await client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert me_resp.status_code == 200
    assert me_resp.json()["preferred_lang"] == "te"


@pytest.mark.asyncio
async def test_otp_flow_and_free_listing_quota(client: AsyncClient) -> None:
    otp_req = await client.post(
        "/api/v1/auth/otp/request", json={"phone": "9123456789"}
    )
    assert otp_req.status_code == 200
    dev_otp = otp_req.json()["dev_otp"]
    assert dev_otp is not None

    otp_verify = await client.post(
        "/api/v1/auth/otp/verify",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "phone": "9123456789",
            "otp_code": dev_otp,
            "name": "Srinivas Owner",
            "role": "landlord",
        },
    )
    assert otp_verify.status_code == 200
    token = otp_verify.json()["access_token"]
    assert otp_verify.json()["user"]["is_phone_verified"] is True

    headers = {"Authorization": f"Bearer {token}"}
    first_prop = await client.post(
        "/api/v1/properties",
        headers=headers,
        json={
            "title": "Spacious 2BHK near S.N. Colony Temple",
            "rent_amount": 8500,
            "security_deposit": 17000,
            "bhk_type": "2BHK",
            "target_tenant": "Family",
            "neighborhood": "S.N. Colony",
            "landmark": "Near Secretariat",
            "full_address": "Door 4-12, S.N. Colony, Rayachoti",
        },
    )
    assert first_prop.status_code == 201

    # Second free listing by same owner should trigger 402 quota error
    second_prop = await client.post(
        "/api/v1/properties",
        headers=headers,
        json={
            "title": "Another 1BHK in Masapeta",
            "rent_amount": 6000,
            "security_deposit": 12000,
            "bhk_type": "1BHK",
            "target_tenant": "Bachelors",
            "neighborhood": "Masapeta",
            "full_address": "Masapeta Main Street, Rayachoti",
        },
    )
    assert second_prop.status_code == 402
