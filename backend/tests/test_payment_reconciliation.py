import uuid
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio

from app.config import settings
from app.models.payment import Payment, PaymentStatus
from app.models.property import Property, PlanTier
from app.services import payment_reconciliation as service


@pytest_asyncio.fixture
async def recorded_order(client, db_session, monkeypatch):
    signup = await client.post("/api/v1/auth/signup", json={
        "legal_version": "2026-12-17.1", "legal_accepted": True,
        "name": "Recovery Owner", "phone": "9000088888", "password": "password123", "role": "landlord",
    })
    headers = {"Authorization": f"Bearer {signup.json()['access_token']}"}
    prop = await client.post("/api/v1/properties", headers=headers, json={
        "title": "Recovery Test House", "rent_amount": 8000, "security_deposit": 16000,
        "bhk_type": "2BHK", "target_tenant": "Family", "neighborhood": "Bethal Colony",
        "full_address": "Bethal Colony, Rayachoti",
    })
    assert prop.status_code == 201, prop.text
    prop_id = uuid.UUID(prop.json()["id"])
    order = await client.post("/api/v1/payments/create-order", headers=headers,
                              json={"property_id": str(prop_id), "plan_purchased": "Boost"})
    assert order.status_code == 201, order.text
    payment_id = uuid.UUID(order.json()["payment_id"])
    payment = await db_session.get(Payment, payment_id)
    payment.razorpay_order_id = "order_fixtureRecovery"
    await db_session.commit()
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "fixture")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "fixture")
    entity = {"id": "pay_fixtureRecovery", "status": "captured", "amount": payment.amount,
              "currency": "INR", "order_id": payment.razorpay_order_id, "amount_refunded": 0,
              "refund_status": None}
    return payment_id, prop_id, entity


@pytest.mark.asyncio
async def test_dry_run_then_apply_once(db_session, recorded_order, monkeypatch):
    payment_id, prop_id, entity = recorded_order
    fetch = AsyncMock(return_value={"count": 1, "items": [entity]})
    monkeypatch.setattr(service, "_provider_call", fetch)
    assert await service.reconcile_recorded_order(db_session, entity["order_id"]) == "eligible"
    assert (await db_session.get(Payment, payment_id)).status == PaymentStatus.PENDING
    assert (await db_session.get(Property, prop_id)).plan_tier == PlanTier.FREE
    assert await service.reconcile_recorded_order(db_session, entity["order_id"], apply=True) == "reconciled"
    payment = await db_session.get(Payment, payment_id)
    prop = await db_session.get(Property, prop_id)
    assert payment.status == PaymentStatus.COMPLETED
    assert payment.razorpay_payment_id == entity["id"]
    assert prop.plan_tier == PlanTier.BOOST
    expiry = prop.plan_expires_at
    assert await service.reconcile_recorded_order(db_session, entity["order_id"], apply=True) == "already_completed"
    assert (await db_session.get(Property, prop_id)).plan_expires_at == expiry
    assert fetch.await_count == 2


@pytest.mark.asyncio
@pytest.mark.parametrize("changes,expected", [
    ({"status": "authorized"}, "not_captured"),
    ({"amount": 1}, "manual_review"),
    ({"currency": "USD"}, "manual_review"),
    ({"amount_refunded": 100}, "manual_review"),
    ({"order_id": "order_other"}, "manual_review"),
    ({"status": "refunded"}, "manual_review"),
])
async def test_unsafe_provider_data_never_activates(db_session, recorded_order, monkeypatch, changes, expected):
    payment_id, prop_id, entity = recorded_order
    order_id = entity["order_id"]
    entity.update(changes)
    monkeypatch.setattr(service, "_provider_call", AsyncMock(return_value={"count": 1, "items": [entity]}))
    assert await service.reconcile_recorded_order(db_session, order_id, apply=True) == expected
    assert (await db_session.get(Payment, payment_id)).status == PaymentStatus.PENDING
    assert (await db_session.get(Property, prop_id)).plan_tier == PlanTier.FREE


def test_collection_validation():
    matching = {"id": "pay_test", "status": "captured", "amount": 29900, "currency": "INR",
                "order_id": "order_test", "amount_refunded": 0, "refund_status": None}
    for malformed in [None, {}, {"count": 2, "items": [matching]},
                      {"count": 2, "items": [matching, matching]}, {"count": 1, "items": [None]}]:
        assert service._captured_id(malformed, "order_test", 29900, "INR") == ("manual_review", None)


@pytest.mark.asyncio
async def test_unknown_or_mock_order_never_calls_provider(db_session, monkeypatch):
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "fixture")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "fixture")
    fetch = AsyncMock()
    monkeypatch.setattr(service, "_provider_call", fetch)
    assert await service.reconcile_recorded_order(db_session, "order_mock_123") == "invalid_order"
    assert await service.reconcile_recorded_order(db_session, "order_unknown") == "unknown_order"
    fetch.assert_not_awaited()


@pytest.mark.asyncio
async def test_recover_previously_failed_attempt(db_session, recorded_order, monkeypatch):
    payment_id, prop_id, entity = recorded_order
    payment = await db_session.get(Payment, payment_id)
    payment.status = PaymentStatus.FAILED
    payment.failure_reason = "Payment failed"
    await db_session.commit()
    monkeypatch.setattr(service, "_provider_call", AsyncMock(return_value={"count": 1, "items": [entity]}))
    assert await service.reconcile_recorded_order(db_session, entity["order_id"], apply=True) == "reconciled"
    payment = await db_session.get(Payment, payment_id)
    assert payment.status == PaymentStatus.COMPLETED
    assert payment.failure_reason is None
    assert (await db_session.get(Property, prop_id)).plan_tier == PlanTier.BOOST
