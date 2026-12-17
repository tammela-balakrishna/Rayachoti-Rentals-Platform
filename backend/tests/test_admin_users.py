"""Tests for Admin overview, user management (field assistants/owners/tenants), and agent assignment."""

from httpx import AsyncClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User, UserRole
from app.utils.security import create_access_token, hash_password


@pytest.mark.asyncio
async def test_admin_user_management_rbac_and_crud(
    client: AsyncClient, db_session: AsyncSession, monkeypatch
) -> None:
    admin = User(
        name="Super Admin",
        phone="+919848000001",
        password_hash=hash_password("admin1234"),
        role=UserRole.ADMIN,
        is_phone_verified=True,
    )
    tenant = User(
        name="Normal Tenant",
        phone="+919848000002",
        password_hash=hash_password("tenant1234"),
        role=UserRole.TENANT,
        is_phone_verified=True,
    )
    db_session.add_all([admin, tenant])
    await db_session.commit()
    await db_session.refresh(admin)
    await db_session.refresh(tenant)

    import uuid
    admin.auth_user_id = uuid.uuid4()
    await db_session.commit()
    async def verified(token):
        assert token == "mock-admin-supabase"
        return admin.auth_user_id, {"amr": [{"method":"password"},{"method":"totp"}], "aal":"aal2"}
    monkeypatch.setattr("app.utils.deps.verified_session_claims", verified)
    admin_headers = {"Authorization": "Bearer mock-admin-supabase"}
    tenant_headers = {
        "Authorization": f"Bearer {create_access_token(tenant.id, tenant.role.value)}"
    }

    # Tenant cannot access admin endpoints
    forbidden = await client.get("/api/v1/admin/users", headers=tenant_headers)
    assert forbidden.status_code == 403

    # Admin creates a Field Assistant and an Owner
    create_agent = await client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "name": "Ravi Field Assistant",
            "email": "agent@example.com",
            "phone": "9848055111",
            "password": "password123",
            "role": "field_agent",
            "is_phone_verified": True,
        },
    )
    assert create_agent.status_code == 201
    agent_id = create_agent.json()["id"]
    assert create_agent.json()["role"] == "field_agent"

    create_owner = await client.post(
        "/api/v1/admin/users",
        headers=admin_headers,
        json={
            "name": "Suresh Owner",
            "phone": "9848055222",
            "password": "password123",
            "role": "landlord",
            "is_phone_verified": False,
        },
    )
    assert create_owner.status_code == 201
    owner_id = create_owner.json()["id"]

    # Overview counts reflect all roles
    overview = await client.get("/api/v1/admin/overview", headers=admin_headers)
    assert overview.status_code == 200
    assert overview.json()["field_agents_count"] == 1
    assert overview.json()["landlords_count"] == 1
    assert overview.json()["tenants_count"] == 1
    assert overview.json()["admins_count"] == 1

    # Filter users by role=field_agent
    agents_list = await client.get(
        "/api/v1/admin/users",
        headers=admin_headers,
        params={"role": "field_agent"},
    )
    assert agents_list.status_code == 200
    assert len(agents_list.json()) == 1
    assert agents_list.json()[0]["id"] == agent_id

    # Admin updates owner phone verification & role
    patch_owner = await client.patch(
        f"/api/v1/admin/users/{owner_id}",
        headers=admin_headers,
        json={"is_phone_verified": True, "name": "Suresh Reddy"},
    )
    assert patch_owner.status_code == 200
    assert patch_owner.json()["is_phone_verified"] is True
    assert patch_owner.json()["name"] == "Suresh Reddy"

    # Self-demote & self-delete are blocked
    self_demote = await client.patch(
        f"/api/v1/admin/users/{admin.id}",
        headers=admin_headers,
        json={"role": "tenant"},
    )
    assert self_demote.status_code == 400

    self_delete = await client.delete(
        f"/api/v1/admin/users/{admin.id}", headers=admin_headers
    )
    assert self_delete.status_code == 400

    # Admin deletes created owner cleanly
    del_owner = await client.delete(
        f"/api/v1/admin/users/{owner_id}", headers=admin_headers
    )
    assert del_owner.status_code == 200
