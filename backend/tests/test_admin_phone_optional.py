"""Phone-free admin provisioning, activation and server-side access rules."""
import uuid

import pytest
from sqlalchemy.exc import IntegrityError

from app.models.user import User, UserRole
from app.utils.security import hash_password, create_access_token

HEADERS = {"Authorization": "Bearer test-supabase"}
PASSWORD = "migration-password123"


def claims(mfa=False, email="admin@example.com"):
    return {
        "_verified_email": email,
        "amr": [{"method": "password"}] + ([{"method": "totp"}] if mfa else []),
        "aal": "aal2" if mfa else "aal1",
    }


def mock_auth(monkeypatch, identity, state):
    async def verified_user(token):
        return identity, state["_verified_email"]

    async def verified_claims(token):
        return identity, state

    monkeypatch.setattr("app.utils.deps.verified_session_claims", verified_claims)
    monkeypatch.setattr("app.services.supabase_onboarding.verify_supabase_user", verified_user)
    monkeypatch.setattr("app.services.supabase_onboarding.verified_session_claims", verified_claims)


@pytest.mark.asyncio
async def test_phone_free_admin_activation_requires_mfa_and_previous_password(client, db_session, monkeypatch):
    admin = User(name="Admin User", email="admin@example.com", role=UserRole.ADMIN,
                 password_hash=hash_password(PASSWORD))
    db_session.add(admin)
    await db_session.commit()
    old_id = admin.id
    identity = uuid.uuid4()
    state = claims()
    mock_auth(monkeypatch, identity, state)
    url = "/api/v1/auth/supabase/link"
    me = await client.get("/api/v1/auth/me", headers=HEADERS)
    assert me.status_code == 403
    assert me.json()["detail"] == "Administrator account activation required."
    assert (await client.post(url, headers=HEADERS, json={"password": PASSWORD})).status_code == 403
    assert (await client.get("/api/v1/admin/overview", headers=HEADERS)).status_code == 403
    state.update(claims(True))
    assert (await client.post(url, headers=HEADERS, json={"password": "wrong"})).status_code == 401
    assert (await client.get("/api/v1/admin/overview", headers=HEADERS)).status_code == 403
    result = await client.post(url, headers=HEADERS, json={"password": PASSWORD})
    assert result.status_code == 200, result.text
    assert result.json()["id"] == str(old_id)
    assert result.json()["phone"] is None
    assert result.json()["role"] == "admin"
    await db_session.refresh(admin)
    assert admin.auth_user_id == identity and admin.password_hash == "!supabase-only"
    assert (await client.post(url, headers=HEADERS, json={"password": PASSWORD})).status_code == 200
    assert (await client.get("/api/v1/admin/overview", headers=HEADERS)).status_code == 200
    assert (await client.get("/api/v1/auth/me", headers=HEADERS)).json()["phone"] is None
    state.update(claims(False))
    assert (await client.get("/api/v1/admin/overview", headers=HEADERS)).status_code == 403
    legacy = {"Authorization": "Bearer " + create_access_token(old_id, "admin")}
    assert (await client.get("/api/v1/admin/overview", headers=legacy)).status_code == 403


@pytest.mark.asyncio
async def test_existing_admin_phone_preserved_and_email_link_scoped(client, db_session, monkeypatch):
    admin = User(name="Old Admin", email="admin@example.com", role=UserRole.ADMIN,
                 phone="+919876543210", password_hash=hash_password(PASSWORD))
    tenant = User(name="Tenant", email="tenant@example.com", role=UserRole.TENANT,
                  phone="+919876543211", password_hash=hash_password(PASSWORD))
    db_session.add_all([admin, tenant])
    await db_session.commit()
    state = claims(True, "tenant@example.com")
    identity = uuid.uuid4()
    mock_auth(monkeypatch, identity, state)
    url = "/api/v1/auth/supabase/link"
    assert (await client.post(url, headers=HEADERS, json={"password": PASSWORD})).status_code == 401
    state.update(claims(True, "attacker@example.com"))
    assert (await client.post(url, headers=HEADERS, json={"password": PASSWORD})).status_code == 401
    state.update(claims(True))
    state["amr"] = [{"method": "oauth"}, {"method": "totp"}]
    assert (await client.post(url, headers=HEADERS, json={"password": PASSWORD})).status_code == 403
    state.update(claims(True))
    response = await client.post(url, headers=HEADERS, json={"password": PASSWORD})
    assert response.status_code == 200
    assert response.json()["phone"] == "+919876543210"
    assert response.json()["id"] == str(admin.id)
    await db_session.refresh(tenant)
    assert tenant.auth_user_id is None


@pytest.mark.asyncio
async def test_admin_creates_multiple_phone_free_accounts_but_not_other_roles(client, db_session, monkeypatch):
    identity = uuid.uuid4()
    db_session.add(User(name="Operator", email="admin@example.com", role=UserRole.ADMIN,
                        auth_user_id=identity, password_hash="!supabase-only"))
    await db_session.commit()
    mock_auth(monkeypatch, identity, claims(True))
    url = "/api/v1/admin/users"
    row = {"name": "New Administrator", "email": "new@example.com", "password": PASSWORD, "role": "admin"}
    first = await client.post(url, headers=HEADERS, json=row)
    assert first.status_code == 201, first.text
    assert first.json()["phone"] is None and first.json()["is_phone_verified"] is False
    second = await client.post(url, headers=HEADERS, json={**row, "email": "second@example.com"})
    assert second.status_code == 201
    duplicate = await client.post(url, headers=HEADERS, json={**row, "email": "NEW@example.com"})
    assert duplicate.status_code == 409
    for role in ("tenant", "landlord", "field_agent"):
        assert (await client.post(url, headers=HEADERS, json={**row, "role": role})).status_code == 422
    assert (await client.post(url, headers=HEADERS, json={**row, "email": None})).status_code == 422
    detail_url = url + "/" + first.json()["id"]
    for invalid in ({"role": "landlord"}, {"is_phone_verified": True}, {"email": None}):
        assert (await client.patch(detail_url, headers=HEADERS, json=invalid)).status_code == 422
    public = await client.post("/api/v1/auth/supabase/onboard", headers=HEADERS, json={
        "name": "Attempted admin", "role": "admin", "phone": "9876543210",
        "legal_accepted": True, "legal_version": "2026-12-17.1",
    })
    assert public.status_code == 422


@pytest.mark.asyncio
async def test_database_rejects_missing_phone_for_non_admin(db_session):
    db_session.add(User(name="No Phone", email="tenant@example.com", role=UserRole.TENANT,
                        password_hash="test"))
    with pytest.raises(IntegrityError):
        await db_session.commit()
    await db_session.rollback()


def test_additive_migration_preserves_existing_rows_and_refuses_destructive_downgrade():
    """Exercise revision 0005 on a local, disposable database; no production access."""
    import importlib.util
    from pathlib import Path
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations

    path = Path(__file__).resolve().parents[1] / "alembic/versions/20261218_0005_admin_optional_phone.py"
    spec = importlib.util.spec_from_file_location("admin_phone_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(sa.text("""
            CREATE TABLE users (
                id TEXT PRIMARY KEY, phone VARCHAR(20) NOT NULL UNIQUE,
                role TEXT NOT NULL, email TEXT UNIQUE, is_phone_verified BOOLEAN NOT NULL
            )
        """))
        conn.execute(sa.text("INSERT INTO users VALUES ('original', '+919876543210', 'admin', 'old@example.com', TRUE)"))
        migration.op = Operations(MigrationContext.configure(conn))
        migration.upgrade()
        assert conn.execute(sa.text("SELECT * FROM users WHERE id = 'original'")).one() == (
            "original", "+919876543210", "admin", "old@example.com", 1)
        conn.execute(sa.text("INSERT INTO users VALUES ('phonefree', NULL, 'admin', 'new@example.com', FALSE)"))
        with pytest.raises(IntegrityError):
            conn.execute(sa.text("INSERT INTO users VALUES ('invalid', NULL, 'tenant', 'user@example.com', FALSE)"))
        with pytest.raises(RuntimeError, match="phone-free administrators"):
            migration.downgrade()
        assert conn.execute(sa.text("SELECT COUNT(*) FROM users")).scalar_one() == 2
    engine.dispose()
