"""Synthetic, isolated regression coverage for restricted activity history."""
import uuid
import pytest
from sqlalchemy import select
from app.models.admin_audit import AdminAuditEvent
from app.models.user import User, UserRole
from app.models.legal import Grievance
from app.models.property import Property, BHKType
from app.models.field_visit import FieldVerification, FieldVerificationStatus
from app.services.admin_audit import record_admin_event

HEADERS = {"Authorization": "Bearer audit-test-session"}
ROOT = "/api/v1/admin"


async def identity(db, monkeypatch, role=UserRole.ADMIN, mfa=True):
    auth_id = uuid.uuid4()
    actor = User(name="Synthetic operator", email="operator@example.test",
                 phone="+918000000001", role=role, auth_user_id=auth_id,
                 password_hash="!supabase-only")
    db.add(actor)
    await db.commit()
    claims = {"aal": "aal2" if mfa else "aal1",
              "amr": [{"method": "password"}] + ([{"method": "totp"}] if mfa else [])}

    async def verified(token):
        assert token == "audit-test-session"
        return auth_id, claims

    monkeypatch.setattr("app.utils.deps.verified_session_claims", verified)
    return actor, claims


@pytest.mark.asyncio
async def test_admin_user_and_grievance_actions_record_only_field_names(client, db_session, monkeypatch):
    actor, claims = await identity(db_session, monkeypatch)
    payload = {"name": "Example owner", "phone": "9000000002", "email": "owner@example.com",
               "password": "synthetic-password-xyz", "role": "landlord"}
    created = await client.post(ROOT + "/users", headers=HEADERS, json=payload)
    assert created.status_code == 201, created.text
    target = created.json()["id"]
    update = await client.patch(ROOT + "/users/" + target, headers=HEADERS,
                                json={"name": "Changed private name", "new_password": "synthetic-new-password"})
    assert update.status_code == 200, update.text
    duplicate = await client.post(ROOT + "/users", headers=HEADERS, json=payload)
    assert duplicate.status_code == 409
    complaint = Grievance(user_id=uuid.UUID(target), category="other", description="Synthetic private complaint")
    db_session.add(complaint)
    await db_session.commit()
    result = await client.patch("/api/v1/legal/admin/grievances/" + str(complaint.id),
                                headers=HEADERS, json={"status": "resolved", "resolution": "Synthetic private response"})
    assert result.status_code == 200, result.text
    suspended = await client.delete(ROOT + "/users/" + target, headers=HEADERS)
    assert suspended.status_code == 200, suspended.text
    events = await client.get(ROOT + "/audit-events", headers=HEADERS)
    assert events.status_code == 200, events.text
    rows = events.json()
    assert len(rows) == 4
    assert {r["action"] for r in rows} == {"user_created", "user_updated", "user_suspended", "grievance_resolved"}
    assert all(r["actor_id"] == str(actor.id) and r["actor_role"] == "admin" for r in rows)
    assert next(r for r in rows if r["action"] == "user_updated")["fields"] == ["name", "new_password"]
    for value in (payload["password"], payload["email"], payload["phone"], "Changed private name",
                  "synthetic-new-password", "Synthetic private response", "Synthetic private complaint"):
        assert value not in events.text
    page = (await client.get(ROOT + "/audit-events", headers=HEADERS, params={"limit": 2})).json()
    next_page = (await client.get(ROOT + "/audit-events", headers=HEADERS,
                 params={"limit": 2, "before": page[-1]["created_at"],
                         "before_id": page[-1]["id"]})).json()
    assert len(next_page) == 2 and not ({r["id"] for r in page} & {r["id"] for r in next_page})
    assert (await client.get(ROOT + "/audit-events", headers=HEADERS, params={"limit": 101})).status_code == 422
    assert (await client.get(ROOT + "/audit-events", headers=HEADERS, params={"action": "user_updated"})).json()[0]["action"] == "user_updated"
    claims["aal"] = "aal1"
    assert (await client.get(ROOT + "/audit-events", headers=HEADERS)).status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize("role", [UserRole.TENANT, UserRole.LANDLORD, UserRole.FIELD_AGENT])
async def test_audit_denies_nonadmins(client, db_session, monkeypatch, role):
    await identity(db_session, monkeypatch, role, False)
    assert (await client.get(ROOT + "/audit-events", headers=HEADERS)).status_code == 403
    assert (await client.get(ROOT + "/audit-events")).status_code == 401
    assert not (await db_session.scalars(select(AdminAuditEvent))).all()


@pytest.mark.asyncio
async def test_audit_transaction_rolls_back(db_session, monkeypatch):
    actor, _ = await identity(db_session, monkeypatch)
    record_admin_event(db_session, actor, actor.id, "user_updated", {"name", "arbitrary-sensitive-value"})
    await db_session.flush()
    assert (await db_session.scalars(select(AdminAuditEvent))).one().fields == ["name"]
    await db_session.rollback()
    assert not (await db_session.scalars(select(AdminAuditEvent))).all()


@pytest.mark.asyncio
async def test_field_agent_visit_is_audited_but_unassigned_visit_is_denied(client, db_session, monkeypatch):
    actor, _ = await identity(db_session, monkeypatch, UserRole.FIELD_AGENT, False)
    owner = User(name="Synthetic owner", phone="+918000000002", role=UserRole.LANDLORD,
                 password_hash="!supabase-only")
    db_session.add(owner)
    await db_session.flush()
    prop = Property(owner_id=owner.id, slug="audit-test-home", title="Synthetic house",
                    neighborhood="Masapeta", rent_amount=5000, security_deposit=10000,
                    bhk_type=BHKType.TWO_BHK, full_address="Synthetic")
    db_session.add(prop)
    await db_session.flush()
    assigned = FieldVerification(property_id=prop.id, requested_by_id=owner.id,
                                 assigned_agent_id=actor.id, status=FieldVerificationStatus.ASSIGNED)
    unassigned = FieldVerification(property_id=prop.id, requested_by_id=owner.id,
                                   status=FieldVerificationStatus.ASSIGNED)
    db_session.add_all([assigned, unassigned])
    await db_session.commit()
    denied = await client.patch(ROOT + "/verifications/" + str(unassigned.id),
                                headers=HEADERS, json={"status": "Visited"})
    assert denied.status_code == 403
    allowed = await client.patch(ROOT + "/verifications/" + str(assigned.id),
                                 headers=HEADERS, json={"status": "Visited", "visit_notes": "Private synthetic note"})
    assert allowed.status_code == 200, allowed.text
    row = (await db_session.scalars(select(AdminAuditEvent))).one()
    assert row.actor_role == "field_agent" and row.target_id == assigned.id
    assert row.fields == ["status", "visit_notes"]
