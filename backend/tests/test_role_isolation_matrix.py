"""Permission matrix for administrative APIs. All identities and DB are synthetic."""
import uuid
import pytest
from app.models.user import User, UserRole
from app.utils.security import hash_password

ROOT = "/api/v1/admin"
TOKEN = {"Authorization": "Bearer role-matrix-mocked-supabase"}

@pytest.mark.asyncio
@pytest.mark.parametrize("role", [
    UserRole.TENANT,
    UserRole.LANDLORD,
    UserRole.FIELD_AGENT,
])
async def test_non_admin_synthetic_supabase_user_denied_admin_apis(
    client, db_session, monkeypatch, role
):
    identity = uuid.uuid4()
    actor = User(
        name="Synthetic user",
        phone=f"+91{8000000000 + list(UserRole).index(role)}",
        email=f"{role.value}@example.test",
        role=role,
        auth_user_id=identity,
        password_hash="!supabase-only",
    )
    db_session.add(actor)
    await db_session.commit()

    async def verified(token):
        assert token == "role-matrix-mocked-supabase"
        return identity, {"aal": "aal1", "amr": [{"method": "password"}]}
    monkeypatch.setattr("app.utils.deps.verified_session_claims", verified)

    paths = [
        ("get", f"{ROOT}/overview", None),
        ("get", f"{ROOT}/users", None),
        ("post", f"{ROOT}/users", {"name": "Not allowed", "phone": "9012345678",
                                 "password": "password123", "role": "admin", "email": "x@example.test"}),
        ("patch", f"{ROOT}/users/{actor.id}", {"name": "Illicit update"}),
        ("delete", f"{ROOT}/users/{actor.id}", None),
        ("get", f"{ROOT}/verifications", None) if role != UserRole.FIELD_AGENT else None,
    ]
    for case in paths:
        if case is None:
            continue
        method, url, body = case
        response = await client.request(method.upper(), url, headers=TOKEN, json=body)
        assert response.status_code == 403, (role, method, url, response.text)

    await db_session.refresh(actor)
    assert actor.role == role
    assert actor.name == "Synthetic user"
    assert actor.is_active is True


@pytest.mark.asyncio
async def test_anonymous_admin_apis_require_authentication(client):
    for method, url in [("GET", f"{ROOT}/overview"), ("GET", f"{ROOT}/users"),
                        ("POST", f"{ROOT}/users"), ("DELETE", f"{ROOT}/users/{uuid.uuid4()}")]:
        response = await client.request(method, url)
        assert response.status_code == 401, (method, url, response.status_code)
