import logging
from unittest.mock import AsyncMock
import pytest
from app.config import settings
from app.database import _build_connect_args
from app import lambda_handler


def test_database_connect_timeout_and_tls(monkeypatch):
    monkeypatch.setattr(settings, "DB_SSL_REQUIRE", True)
    args = _build_connect_args("postgresql+asyncpg://example")
    assert args["timeout"] == settings.DB_CONNECT_TIMEOUT
    assert args["ssl"].check_hostname
    assert _build_connect_args("sqlite+aiosqlite:///:memory:") == {}


@pytest.mark.asyncio
async def test_schedule_routing(monkeypatch):
    reminders, digests, push = [AsyncMock(return_value=1) for _ in range(3)]
    monkeypatch.setattr(lambda_handler, "dispatch_availability_reminders", reminders)
    monkeypatch.setattr(lambda_handler, "dispatch_digests", digests)
    monkeypatch.setattr(lambda_handler, "dispatch_push", push)
    monkeypatch.setattr(settings, "FCM_DEDICATED_SCHEDULE", False)
    await lambda_handler.scheduled()
    assert all(m.await_count == 1 for m in (reminders,digests,push))
    await lambda_handler.scheduled({"resources":["arn:aws:events:ap-south-1:123:rule/rayachoti-push-dispatch"]})
    assert (reminders.await_count,digests.await_count,push.await_count)==(1,1,2)
    monkeypatch.setattr(settings, "FCM_DEDICATED_SCHEDULE", True)
    await lambda_handler.scheduled({"resources":["arn:aws:events:ap-south-1:123:rule/rayachoti-rentals-maintenance"]})
    assert (reminders.await_count,digests.await_count,push.await_count)==(2,2,2)


@pytest.mark.asyncio
async def test_request_log_privacy(client, caplog):
    with caplog.at_level(logging.INFO, logger="rayachoti_rentals"):
        response = await client.get("/api/v1/auth/me?secret=private-query", headers={"Authorization":"Bearer private-token"})
    assert response.status_code == 401
    assert response.headers["Cache-Control"] == "private, no-store"
    assert "route=/auth/me" in caplog.text
    assert "private-query" not in caplog.text and "private-token" not in caplog.text
