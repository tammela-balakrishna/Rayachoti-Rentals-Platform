import pytest
from app.models.user import User, UserRole
from app.utils.security import create_access_token, hash_password

@pytest.mark.asyncio
async def test_legal_flow(client, db_session, monkeypatch):
    base = "/api/v1/legal"
    version = (await client.get(base + "/version")).json()["version"]
    payload = {"name":"Test Owner","phone":"9876543210","password":"password123","role":"landlord"}
    assert (await client.post("/api/v1/auth/signup", json=payload)).status_code == 422
    async def signup(phone):
        response = await client.post("/api/v1/auth/signup", json={**payload,"phone":phone,"legal_version":version,"legal_accepted":True})
        assert response.status_code == 201, response.text
        return {"Authorization":"Bearer "+response.json()["access_token"]}
    owner = await signup("9876543210")
    other = await signup("9876543211")
    assert (await client.get(base+"/consent",headers=owner)).json()["accepted"]
    assert (await client.post(base+"/consent",headers=owner,json={"version":"old","accepted":True,"language":"en"})).status_code == 422
    assert (await client.post(base+"/consent",headers=owner,json={"version":version,"accepted":True,"language":"te"})).status_code == 200
    response = await client.post(base+"/grievances",headers=owner,json={"category":"listing","description":"Incorrect property information"})
    assert response.status_code == 201
    item = response.json()["id"]
    assert (await client.get(base+"/grievances",headers=other)).json() == []
    assert (await client.get(base+"/admin/grievances",headers=other)).status_code == 403
    admin = User(name="Admin",phone="+919876543212",password_hash=hash_password("password123"),role=UserRole.ADMIN)
    db_session.add(admin)
    await db_session.commit()
    import uuid
    admin.auth_user_id = uuid.uuid4()
    await db_session.commit()
    async def verified(token):
        assert token == "mock-admin-supabase"
        return admin.auth_user_id, {"amr":[{"method":"password"},{"method":"totp"}],"aal":"aal2"}
    monkeypatch.setattr("app.utils.deps.verified_session_claims", verified)
    headers={"Authorization":"Bearer mock-admin-supabase"}
    assert (await client.patch(base+"/admin/grievances/"+item,headers=headers,json={"status":"resolved","resolution":"Listing corrected"})).status_code == 200
    assert (await client.get(base+"/grievances",headers=owner)).json()[0]["status"] == "resolved"
    assert not (await client.get(base+"/consent",headers=headers)).json()["accepted"]
    assert (await client.post("/api/v1/payments/create-order",headers=headers,json={"property_id":"00000000-0000-0000-0000-000000000001","plan_purchased":"Boost"})).status_code == 428
