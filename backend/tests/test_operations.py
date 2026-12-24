"""Synthetic monitoring, provider protocol and rollout tests; no live calls."""
from datetime import timedelta
from unittest.mock import AsyncMock, Mock
import uuid

import httpx
import pytest
from sqlalchemy import select

from app.config import settings
from app.models.base import utc_now
from app.models.operations import ScheduledJobHealth
from app.models.user import User, UserRole
from app.services.operations import store_job_result, job_status, EXPECTED_REVISION
from app import lambda_handler
from scripts import check_providers, deploy_lambda, verify_release


@pytest.mark.asyncio
async def test_heartbeat_keeps_newest_status_and_last_success(db_session):
    now = utc_now()
    await store_job_result(db_session, "digests", "success", now, 12)
    await store_job_result(db_session, "digests", "failed", now + timedelta(minutes=1), 5)
    await store_job_result(db_session, "digests", "success", now - timedelta(minutes=1), 99)
    await db_session.commit()
    row = (await db_session.scalars(select(ScheduledJobHealth))).one()
    assert row.status == "failed" and row.duration_ms == 5
    assert row.last_success_at.replace(tzinfo=None) == now.replace(tzinfo=None)
    assert job_status("digests", row, now)["status"] == "failed"
    await store_job_result(db_session, "digests", "success", now + timedelta(minutes=2), 7)
    await db_session.commit()
    await db_session.refresh(row)
    assert job_status("digests", row, now + timedelta(minutes=3))["status"] == "healthy"
    assert job_status("digests", row, now + timedelta(hours=1))["status"] == "stale"
    assert job_status("reminders", None, now)["status"] == "unknown"


@pytest.mark.asyncio
async def test_scheduler_records_failure_and_success_without_aborting_other_jobs(monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "staging")
    monkeypatch.setattr(settings, "FCM_DEDICATED_SCHEDULE", False)
    monkeypatch.setattr(lambda_handler, "dispatch_availability_reminders", AsyncMock(side_effect=RuntimeError("private")))
    monkeypatch.setattr(lambda_handler, "dispatch_digests", AsyncMock(return_value=1))
    monkeypatch.setattr(lambda_handler, "dispatch_push", AsyncMock(return_value={"enabled": False}))
    recorded = AsyncMock()
    monkeypatch.setattr(lambda_handler, "persist_job_results", recorded)
    with pytest.raises(RuntimeError, match="reminders"):
        await lambda_handler.scheduled()
    assert [(r[0],r[1]) for r in recorded.await_args.args[0]] == [
        ("reminders","failed"), ("digests","success"), ("push","disabled")]


@pytest.mark.asyncio
async def test_operations_requires_admin_mfa_and_redacts_config(client, db_session, monkeypatch):
    identity = uuid.uuid4()
    actor = User(name="Synthetic admin", email="operator@example.com", role=UserRole.ADMIN,
                 auth_user_id=identity, password_hash="!supabase-only")
    db_session.add(actor)
    await db_session.commit()
    claims = {"aal":"aal1","amr":[{"method":"password"}]}
    async def verified(token): return identity, claims
    monkeypatch.setattr("app.utils.deps.verified_session_claims", verified)
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "private-test-value")
    headers={"Authorization":"Bearer mock-ops"}
    url="/api/v1/admin/operations"
    assert (await client.get(url)).status_code == 401
    assert (await client.get(url,headers=headers)).status_code == 403
    claims.update(aal="aal2",amr=[{"method":"password"},{"method":"totp"}])
    await store_job_result(db_session,"reminders","failed",utc_now(),10)
    await db_session.commit()
    response=await client.get(url,headers=headers)
    assert response.status_code==200, response.text
    data=response.json()
    assert data["database"]["status"]=="healthy" and data["providers"]["gemini"]=="configured"
    assert data["jobs"][0]["status"]=="failed"
    assert "private-test-value" not in response.text
    assert response.headers["Cache-Control"]=="private, no-store"
    # Even an AAL2 tenant may not read operational details.
    actor.role=UserRole.TENANT
    actor.phone="+918000000008"
    await db_session.commit()
    assert (await client.get(url,headers=headers)).status_code==403


@pytest.mark.asyncio
async def test_readiness_fails_closed(client, monkeypatch):
    check = AsyncMock(return_value=False)
    monkeypatch.setattr("app.main.check_release_schema", check)
    assert (await client.get("/ready")).status_code == 503
    check.return_value=True
    assert (await client.get("/ready")).json()=={"status":"ok"}
    check.side_effect=RuntimeError("secret database details")
    response=await client.get("/ready")
    assert response.status_code==503 and "secret" not in response.text


def test_expected_revision_matches_alembic_head():
    from alembic.config import Config
    from alembic.script import ScriptDirectory
    assert ScriptDirectory.from_config(Config("alembic.ini")).get_heads() == [EXPECTED_REVISION]


@pytest.mark.asyncio
async def test_provider_diagnostics_do_not_create_payments_or_deliver_push(monkeypatch):
    monkeypatch.setattr(settings, "SUPABASE_URL", "https://example.supabase.co")
    monkeypatch.setattr(settings, "SUPABASE_PUBLISHABLE_KEY", "supabase-placeholder")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "gemini-placeholder")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_ID", "rzp_test_placeholder")
    monkeypatch.setattr(settings, "RAZORPAY_KEY_SECRET", "razorpay-placeholder")
    monkeypatch.setattr(settings, "FCM_ENABLED", True)
    monkeypatch.setattr(settings, "FIREBASE_SERVICE_ACCOUNT_JSON", "placeholder")
    monkeypatch.setattr(check_providers,"service_account",lambda:{"project_id":"test-rentals"})
    monkeypatch.setattr(check_providers,"access_token",AsyncMock(return_value="synthetic-oauth"))
    requests=[]
    def handler(req):
        requests.append(req)
        return httpx.Response(200,json={"ignored":"private-response"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as client:
        for name in ("supabase","gemini","razorpay","firebase"):
            status=await check_providers.bounded_probe(name,client)
            assert status.startswith("ok") and "private-response" not in status
    assert [r.method for r in requests]==["GET","GET","GET","POST"]
    assert requests[2].url.path=="/v1/orders" and requests[2].url.params["receipt"]=="rr-readonly-connectivity-check"
    assert b'"validate_only":true' in requests[3].content
    assert requests[1].headers["x-goog-api-key"]=="gemini-placeholder"


@pytest.mark.asyncio
async def test_provider_failure_redacted(monkeypatch):
    monkeypatch.setattr(settings,"GEMINI_API_KEY","secret")
    def bad(req): return httpx.Response(403,json={"error":"secret"})
    async with httpx.AsyncClient(transport=httpx.MockTransport(bad)) as client:
        assert await check_providers.bounded_probe("gemini",client)=="failed (HTTP 403)"


def test_release_probe_expectations(monkeypatch):
    class Headers(dict): pass
    def request(url, method="GET", headers=None):
        if method=="OPTIONS": return 200, Headers({"Access-Control-Allow-Origin":"https://site.example"}), b"OK"
        if url.endswith("/auth/me"): return 401, Headers(), b"{}"
        if "/properties" in url: return 200, Headers(), b'{"items":[],"total":0}'
        return 200, Headers(), b'{"status":"ok"}'
    monkeypatch.setattr(verify_release,"request",request)
    verify_release.verify("https://api.example","https://site.example",True)
    with pytest.raises(ValueError):
        verify_release.verify("https://user:secret@api.example","https://site.example")


OLD="123456789012.dkr.ecr.ap-south-1.amazonaws.com/rental@sha256:"+"a"*64
NEW=OLD[:-64]+"b"*64
BASE="https://api.example"
SITE="https://site.example"


def state(image, revision):
    return {"Image":image,"Revision":revision,"State":"Active","Update":"Successful"}


def test_successful_rollout(monkeypatch):
    monkeypatch.setattr(deploy_lambda,"describe",Mock(side_effect=[state(OLD,"old"),state(NEW,"new"),state(NEW,"new")]))
    update=Mock(return_value="new")
    monkeypatch.setattr(deploy_lambda,"update",update)
    monkeypatch.setattr(deploy_lambda,"wait",Mock())
    monkeypatch.setattr(deploy_lambda,"smoke",Mock())
    assert deploy_lambda.rollout("rental","ap-south-1",NEW,BASE,SITE)
    update.assert_called_once_with("rental","ap-south-1",NEW,"old")


def test_failed_candidate_rolls_back_only_its_revision(monkeypatch):
    monkeypatch.setattr(deploy_lambda,"describe",Mock(side_effect=[state(OLD,"old"),state(NEW,"new"),state(NEW,"new"),state(OLD,"restored"),state(OLD,"restored")]))
    update=Mock(side_effect=["new","restored"])
    monkeypatch.setattr(deploy_lambda,"update",update)
    monkeypatch.setattr(deploy_lambda,"wait",Mock())
    monkeypatch.setattr(deploy_lambda,"smoke",Mock(side_effect=[None,RuntimeError("smoke"),None]))
    assert not deploy_lambda.rollout("rental","ap-south-1",NEW,BASE,SITE)
    assert update.call_args_list[1].args==("rental","ap-south-1",OLD,"new")


def test_stable_candidate_with_different_revision_verified_read_only(monkeypatch):
    monkeypatch.setattr(deploy_lambda,"describe",Mock(side_effect=[state(OLD,"old"),state(NEW,"other"),state(NEW,"other")]))
    update=Mock(return_value="ours")
    monkeypatch.setattr(deploy_lambda,"update",update)
    monkeypatch.setattr(deploy_lambda,"wait",Mock())
    smoke=Mock()
    monkeypatch.setattr(deploy_lambda,"smoke",smoke)
    assert deploy_lambda.rollout("rental","ap-south-1",NEW,BASE,SITE)
    assert smoke.call_args_list[-1].args==(BASE,SITE,True)
    update.assert_called_once_with("rental","ap-south-1",NEW,"old")


def test_update_returning_old_revision_cannot_authorize_rollback(monkeypatch):
    monkeypatch.setattr(deploy_lambda,"describe",Mock(side_effect=[state(OLD,"old"),state(NEW,"old")]))
    update=Mock(return_value="old")
    monkeypatch.setattr(deploy_lambda,"update",update)
    monkeypatch.setattr(deploy_lambda,"wait",Mock())
    monkeypatch.setattr(deploy_lambda,"smoke",Mock(side_effect=[None,RuntimeError("smoke")]))
    with pytest.raises(deploy_lambda.DeploymentStopped,match="no rollback attempted"):
        deploy_lambda.rollout("rental","ap-south-1",NEW,BASE,SITE)
    update.assert_called_once_with("rental","ap-south-1",NEW,"old")


@pytest.mark.parametrize("observed,final,smoke_error", [
    (state(NEW,"other"),state(NEW,"other"),RuntimeError("private upstream payload")),
    (state(NEW,"other"),state(NEW,"later"),None),
    (state(NEW,"other"),state(OLD,"later"),None),
    (state(OLD,"other"),state(OLD,"other"),None),
    ({**state(NEW,"other"),"Update":"InProgress"},state(NEW,"other"),None),
    (state(NEW,"ours"),state(NEW,"later"),None),
])
def test_never_rollback_uncertain_or_concurrent_deployment(monkeypatch,observed,final,smoke_error):
    monkeypatch.setattr(deploy_lambda,"describe",Mock(side_effect=[state(OLD,"old"),observed,final]))
    update=Mock(return_value="ours")
    monkeypatch.setattr(deploy_lambda,"update",update)
    monkeypatch.setattr(deploy_lambda,"wait",Mock())
    monkeypatch.setattr(deploy_lambda,"smoke",Mock(side_effect=[None,smoke_error]))
    with pytest.raises(RuntimeError,match="Manual review"):
        deploy_lambda.rollout("rental","ap-south-1",NEW,BASE,SITE)
    assert update.call_count==1


def test_already_active_candidate_is_verified_without_update(monkeypatch):
    monkeypatch.setattr(deploy_lambda,"describe",Mock(side_effect=[state(NEW,"existing"),state(NEW,"existing")]))
    update=Mock()
    monkeypatch.setattr(deploy_lambda,"update",update)
    monkeypatch.setattr(deploy_lambda,"smoke",Mock())
    assert deploy_lambda.rollout("rental","ap-south-1",NEW,BASE,SITE)
    update.assert_not_called()


def test_candidate_smoke_failure_after_concurrent_write_does_not_rollback(monkeypatch):
    monkeypatch.setattr(deploy_lambda,"describe",Mock(side_effect=[state(OLD,"old"),state(NEW,"ours"),state(NEW,"other")]))
    update=Mock(return_value="ours")
    monkeypatch.setattr(deploy_lambda,"update",update)
    monkeypatch.setattr(deploy_lambda,"wait",Mock())
    monkeypatch.setattr(deploy_lambda,"smoke",Mock(side_effect=[None,RuntimeError("private payload")]))
    with pytest.raises(deploy_lambda.DeploymentStopped,match="no rollback attempted"):
        deploy_lambda.rollout("rental","ap-south-1",NEW,BASE,SITE)
    assert update.call_count==1


@pytest.mark.parametrize("error,expected", [
    (deploy_lambda.DeploymentStopped("Candidate image mismatch. Manual review required."),"Candidate image mismatch"),
    (RuntimeError("private provider payload"),"RuntimeError"),
])
def test_deployment_cli_diagnostics_are_sanitized(monkeypatch,capsys,error,expected):
    monkeypatch.setattr("sys.argv",[
        "deploy_lambda","--function","rental","--region","ap-south-1",
        "--image",NEW,"--backend",BASE,"--site",SITE,"--approved",
    ])
    monkeypatch.setattr(deploy_lambda,"rollout",Mock(side_effect=error))
    assert deploy_lambda.main()==1
    output=capsys.readouterr().out
    assert expected in output
    assert "private provider payload" not in output


def test_restore_drill_rejects_non_archive_without_docker(tmp_path, monkeypatch):
    from scripts import restore_drill
    docker = Mock()
    monkeypatch.setattr(restore_drill, "docker", docker)
    archive = tmp_path / "unsafe.sql"
    archive.write_text("SELECT 1;")
    with pytest.raises(ValueError, match="custom-format"):
        restore_drill.drill(archive, 16)
    docker.assert_not_called()


def test_restore_drill_uses_only_isolated_docker_and_cleans_up(tmp_path, monkeypatch):
    from scripts import restore_drill
    archive = tmp_path / "synthetic.dump"
    archive.write_bytes(b"PGDMP")
    calls = []
    def fake(*args, **kwargs):
        calls.append(args)
        statement = args[-1]
        if statement.startswith("SELECT count(*) FROM information_schema"):
            return b"5\n"
        if statement.startswith("SELECT count(*) FROM pg_constraint"):
            return b"0\n"
        if "pg_restore" in args:
            assert kwargs["stdin"].read(5) == b"PGDMP"
        return b""
    monkeypatch.setattr(restore_drill, "docker", fake)
    restore_drill.drill(archive, 16)
    assert calls[0][:5] == ("run", "-d", "--rm", "--network", "none")
    assert "-p" not in calls[0] and "-v" not in calls[0]
    assert calls[-1][:3] == ("rm", "-f", "-v")
