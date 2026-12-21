"""Security regression tests using only isolated database and mocked providers."""
import hashlib
import hmac
import uuid
from unittest.mock import AsyncMock

import pytest
from fastapi import HTTPException
from httpx import ASGITransport, AsyncClient

from app import lambda_handler
from app.config import settings
from app.services import auth_rate_limit
from app.services.payment_service import _provider_call, _verify_hmac_sha256
from app.utils.request_guard import MAX_BODY_BYTES, RequestGuard


@pytest.mark.asyncio
async def test_validation_privacy_and_security_headers(client):
    response = await client.post("/api/v1/auth/signup", json={"password": "secret-do-not-echo"})
    assert response.status_code == 422
    assert "secret-do-not-echo" not in response.text
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["cache-control"] == "private, no-store"
    assert uuid.UUID(response.headers["x-request-id"])


@pytest.mark.asyncio
async def test_oversized_payloads(client):
    response = await client.post("/api/v1/auth/signup", content=b"x" * (MAX_BODY_BYTES + 1))
    assert response.status_code == 413

    async def chunks():
        yield b"x" * (MAX_BODY_BYTES // 2 + 1)
        yield b"x" * (MAX_BODY_BYTES // 2 + 1)

    response = await client.post("/api/v1/auth/signup", content=chunks())
    assert response.status_code == 413


@pytest.mark.asyncio
@pytest.mark.parametrize("body", [b'{', b'{"event":"payment.captured","payload":[]}', b'{"event":123}'])
async def test_malformed_signed_webhook(client, body):
    signature = hmac.new(settings.RAZORPAY_WEBHOOK_SECRET.encode(), body, hashlib.sha256).hexdigest()
    result = await client.post("/api/v1/payments/webhook", content=body,
                               headers={"X-Razorpay-Signature": signature})
    assert result.status_code == 400


def test_invalid_signature_format():
    assert not _verify_hmac_sha256(b"body", "secret", "é" * 64)


@pytest.mark.asyncio
async def test_rate_limit_clock_skew(db_session, monkeypatch):
    clock = [1200]
    monkeypatch.setattr(auth_rate_limit.time, "time", lambda: clock[0])
    await auth_rate_limit.rate_limit(db_session, "test", "identifier", 1)
    for now in (1200, 600):
        clock[0] = now
        with pytest.raises(HTTPException) as caught:
            await auth_rate_limit.rate_limit(db_session, "test", "identifier", 1)
        assert caught.value.status_code == 429
    clock[0] = 1800
    await auth_rate_limit.rate_limit(db_session, "test", "identifier", 1)


@pytest.mark.asyncio
async def test_scheduler_isolates_failures(monkeypatch, caplog):
    failed = AsyncMock(side_effect=ValueError("secret-do-not-log"))
    digests, push = AsyncMock(return_value={}), AsyncMock(return_value={})
    monkeypatch.setattr(lambda_handler, "dispatch_availability_reminders", failed)
    monkeypatch.setattr(lambda_handler, "dispatch_digests", digests)
    monkeypatch.setattr(lambda_handler, "dispatch_push", push)
    monkeypatch.setattr(settings, "FCM_DEDICATED_SCHEDULE", False)
    with pytest.raises(RuntimeError, match="reminders"):
        await lambda_handler.scheduled()
    digests.assert_awaited_once()
    push.assert_awaited_once()
    assert "secret-do-not-log" not in caplog.text


@pytest.mark.asyncio
async def test_unhandled_error_is_sanitized(caplog):
    async def broken(scope, receive, send):
        raise RuntimeError("secret-do-not-log")
    async with AsyncClient(transport=ASGITransport(app=RequestGuard(broken, production=True)),
                           base_url="https://test") as client:
        response = await client.get("/")
    assert response.status_code == 500
    assert "secret-do-not-log" not in response.text + caplog.text
    assert response.headers["strict-transport-security"] == "max-age=31536000"

@pytest.mark.asyncio
async def test_provider_timeout_and_error_privacy(caplog):
    def unavailable(*args, **kwargs):
        assert kwargs["timeout"] == (3, 8)
        raise TimeoutError("secret-do-not-log")
    with pytest.raises(HTTPException) as caught:
        await _provider_call(unavailable, {"amount": 100})
    assert caught.value.status_code == 503
    assert "secret-do-not-log" not in caught.value.detail + caplog.text


@pytest.mark.asyncio
async def test_retryable_push_failure_is_not_reported_as_success(monkeypatch):
    monkeypatch.setattr(lambda_handler, "dispatch_push", AsyncMock(return_value={"retry": True}))
    event = {"resources": ["arn:aws:events:ap-south-1:123:rule/rayachoti-push-dispatch"]}
    with pytest.raises(RuntimeError, match="push"):
        await lambda_handler.scheduled(event)
