"""Tests for Razorpay order creation, mock/HMAC verification, webhooks, and admin verification."""

import hashlib
import hmac
import json
import uuid

from httpx import AsyncClient
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.models.field_visit import FieldVerification
from app.models.user import User, UserRole
from app.utils.security import create_access_token, hash_password


def _sign_webhook(body: bytes, secret: str) -> str:
    return hmac.new(secret.encode("utf-8"), body, hashlib.sha256).hexdigest()


@pytest.mark.asyncio
async def test_assisted_plan_upgrade_and_field_verification(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
) -> None:
    landlord_resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "name": "Prakash Owner",
            "phone": "9000011111",
            "password": "password123",
            "role": "landlord",
        },
    )
    landlord_token = landlord_resp.json()["access_token"]

    prop_resp = await client.post(
        "/api/v1/properties",
        headers={"Authorization": f"Bearer {landlord_token}"},
        json={
            "title": "3BHK Independent House Bethal Colony",
            "rent_amount": 13500,
            "security_deposit": 27000,
            "bhk_type": "3BHK",
            "target_tenant": "Family",
            "neighborhood": "Bethal Colony",
            "full_address": "Bethal Colony, Rayachoti",
        },
    )
    prop_id = prop_resp.json()["id"]

    order_resp = await client.post(
        "/api/v1/payments/create-order",
        headers={"Authorization": f"Bearer {landlord_token}"},
        json={"property_id": prop_id, "plan_purchased": "Assisted"},
    )
    assert order_resp.status_code == 201
    order_data = order_resp.json()
    assert order_data["amount_paise"] == settings.ASSISTED_PLAN_PRICE_PAISE
    assert order_data["mock_mode"] is True
    duplicate = await client.post(
        "/api/v1/payments/create-order",
        headers={"Authorization": f"Bearer {landlord_token}"},
        json={"property_id": prop_id, "plan_purchased": "Assisted"},
    )
    assert duplicate.status_code == 201
    assert duplicate.json()["payment_id"] == order_data["payment_id"]
    assert duplicate.json()["razorpay_order_id"] == order_data["razorpay_order_id"]

    verify_resp = await client.post(
        "/api/v1/payments/verify",
        headers={"Authorization": f"Bearer {landlord_token}"},
        json={
            "razorpay_order_id": order_data["razorpay_order_id"],
            "razorpay_payment_id": "pay_mock_123456",
            "razorpay_signature": "mock_signature_placeholder",
        },
    )
    assert verify_resp.status_code == 200
    assert verify_resp.json()["status"] == "Completed"

    # Field verification request should have been created automatically
    fv = (
        await db_session.execute(
            select(FieldVerification).where(
                FieldVerification.property_id == uuid.UUID(prop_id)
            )
        )
    ).scalar_one_or_none()
    assert fv is not None
    assert fv.status.value == "Requested"

    # Seed field agent and mark property Verified
    agent = User(
        name="Bala Field Agent",
        phone="+919000022222",
        password_hash=hash_password("agent1234"),
        role=UserRole.FIELD_AGENT,
        is_phone_verified=True,
    )
    db_session.add(agent)
    await db_session.commit()
    await db_session.refresh(agent)

    agent_token = create_access_token(agent.id, agent.role.value)
    agent_headers = {"Authorization": f"Bearer {agent_token}"}
    endpoint = f"/api/v1/admin/verifications/{fv.id}"
    assert (await client.patch(endpoint, headers=agent_headers, json={"status":"Verified"})).status_code == 403
    assert (await client.get("/api/v1/admin/verifications", headers=agent_headers)).json() == []
    admin = User(name="Review Admin", phone="+919000022223", password_hash=hash_password("admin1234"), role=UserRole.ADMIN, auth_user_id=uuid.uuid4())
    db_session.add(admin)
    await db_session.commit()
    async def claims(token):
        assert token == "mock-admin"
        return admin.auth_user_id, {"amr":[{"method":"password"},{"method":"totp"}],"aal":"aal2"}
    monkeypatch.setattr("app.utils.deps.verified_session_claims", claims)
    admin_headers = {"Authorization":"Bearer mock-admin"}
    assignment = await client.patch(endpoint,headers=admin_headers,json={"status":"Assigned","assigned_agent_id":str(agent.id)})
    assert assignment.status_code == 200
    assert (await client.patch(endpoint, headers=agent_headers, json={"status":"Verified"})).status_code == 403
    visited = await client.patch(endpoint,headers=agent_headers,json={"status":"Visited","visit_notes":"Physically inspected property."})
    assert visited.status_code == 200
    approve_resp = await client.patch(endpoint,headers=admin_headers,json={"status":"Verified"})
    assert approve_resp.status_code == 200
    assert approve_resp.json()["status"] == "Verified"

    # Property should now reflect Assisted tier & is_verified=True
    detail_resp = await client.get(f"/api/v1/properties/{prop_id}")
    assert detail_resp.status_code == 200
    assert detail_resp.json()["plan_tier"] == "Assisted"
    assert detail_resp.json()["is_verified"] is True


@pytest.mark.asyncio
async def test_razorpay_webhook_signature_and_idempotency(
    client: AsyncClient,
) -> None:
    landlord_resp = await client.post(
        "/api/v1/auth/signup",
        json={
            "legal_version": "2026-12-17.1", "legal_accepted": True,
            "name": "Webhook Owner",
            "phone": "9000033333",
            "password": "password123",
            "role": "landlord",
        },
    )
    token = landlord_resp.json()["access_token"]

    prop_resp = await client.post(
        "/api/v1/properties",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "title": "Commercial Shop on Kadapa Road",
            "rent_amount": 18000,
            "security_deposit": 50000,
            "bhk_type": "Shop",
            "target_tenant": "Any",
            "neighborhood": "Kadapa Road",
            "full_address": "Kadapa Road, Rayachoti",
        },
    )
    prop_id = prop_resp.json()["id"]

    order_resp = await client.post(
        "/api/v1/payments/create-order",
        headers={"Authorization": f"Bearer {token}"},
        json={"property_id": prop_id, "plan_purchased": "Boost"},
    )
    order_id = order_resp.json()["razorpay_order_id"]

    webhook_body = json.dumps(
        {
            "event": "payment.captured",
            "payload": {
                "payment": {
                    "entity": {
                        "id": "pay_webhook_999",
                        "order_id": order_id,
                    }
                }
            },
        }
    ).encode("utf-8")

    # Bad signature rejected
    bad_wh = await client.post(
        "/api/v1/payments/webhook",
        content=webhook_body,
        headers={"X-Razorpay-Signature": "invalid_sig"},
    )
    assert bad_wh.status_code == 400

    # Valid signature activates Boost plan
    sig = _sign_webhook(webhook_body, settings.RAZORPAY_WEBHOOK_SECRET or "")
    ok_wh = await client.post(
        "/api/v1/payments/webhook",
        content=webhook_body,
        headers={"X-Razorpay-Signature": sig},
    )
    assert ok_wh.status_code == 200
    assert ok_wh.json()["status"] == "processed"

    detail_first = await client.get(f"/api/v1/properties/{prop_id}")
    expires_first = detail_first.json()["plan_expires_at"]
    assert detail_first.json()["plan_tier"] == "Boost"

    # Duplicate webhook is idempotent (expiry timestamp unchanged)
    dup_wh = await client.post(
        "/api/v1/payments/webhook",
        content=webhook_body,
        headers={"X-Razorpay-Signature": sig},
    )
    assert dup_wh.status_code == 200
    detail_second = await client.get(f"/api/v1/properties/{prop_id}")
    assert detail_second.json()["plan_expires_at"] == expires_first
