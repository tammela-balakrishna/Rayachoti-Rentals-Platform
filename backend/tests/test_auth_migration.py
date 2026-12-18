import uuid
from datetime import datetime, timezone, timedelta
import jwt
import pytest
from fastapi import HTTPException
from app.config import settings
from app.models.user import User, UserRole
from app.utils.security import create_access_token, hash_password
from app.services.auth_rate_limit import rate_limit
from app.services import supabase_auth

def bearer(token):
    return {"Authorization": "Bearer "+token}

@pytest.mark.asyncio
async def test_admin_requires_mfa_on_all_tokens(client, db_session, monkeypatch):
    admin=User(name="Admin",phone="+919876543210",email="admin@example.test",role=UserRole.ADMIN,password_hash=hash_password("password123"))
    db_session.add(admin);await db_session.commit()
    assert (await client.get("/api/v1/admin/overview",headers=bearer(create_access_token(admin.id,"admin")))).status_code==403
    assert (await client.post("/api/v1/auth/login",json={"phone":"9876543210","password":"password123"})).status_code==403
    admin.auth_user_id=uuid.uuid4();await db_session.commit()
    claims={"amr":[{"method":"password"}],"aal":"aal1"}
    async def verified(token):return admin.auth_user_id,claims
    monkeypatch.setattr("app.utils.deps.verified_session_claims",verified)
    assert (await client.get("/api/v1/admin/overview",headers=bearer("mock"))).status_code==403
    claims.update(amr=[{"method":"password"},{"method":"totp"}],aal="aal2")
    assert (await client.get("/api/v1/admin/overview",headers=bearer("mock"))).status_code==200

@pytest.mark.asyncio
async def test_link_preserves_identity_and_disables_legacy(client,db_session,monkeypatch):
    user=User(name="Owner",phone="+919876543210",email="owner@example.test",role=UserRole.LANDLORD,password_hash=hash_password("oldpassword"))
    db_session.add(user);await db_session.commit()
    old_id=user.id;legacy=create_access_token(old_id,"landlord");identity=uuid.uuid4()
    async def verified_user(token):return identity,"owner@example.test"
    async def verified_claims(token):return identity,{"amr":[{"method":"password"}],"aal":"aal1","_verified_email":"owner@example.test"}
    monkeypatch.setattr("app.services.supabase_onboarding.verify_supabase_user",verified_user)
    monkeypatch.setattr("app.services.supabase_onboarding.verified_session_claims",verified_claims)
    monkeypatch.setattr("app.utils.deps.verified_session_claims",verified_claims)
    payload={"phone":"9876543210","password":"wrong"}
    assert (await client.post("/api/v1/auth/supabase/link",headers=bearer("mock"),json=payload)).status_code==401
    payload["password"]="oldpassword"
    response=await client.post("/api/v1/auth/supabase/link",headers=bearer("mock"),json=payload)
    assert response.status_code==200,response.text
    assert response.json()["id"]==str(old_id) and response.json()["role"]=="landlord"
    await db_session.refresh(user);assert user.auth_user_id==identity
    assert user.password_hash=="!supabase-only"
    assert (await client.post("/api/v1/auth/supabase/link",headers=bearer("mock"),json=payload)).status_code==200
    assert (await client.get("/api/v1/auth/me",headers=bearer(legacy))).status_code==401
    assert (await client.get("/api/v1/auth/me",headers=bearer("mock"))).json()["id"]==str(old_id)

@pytest.mark.asyncio
async def test_oauth_restricted_and_duplicate_onboarding(client,db_session,monkeypatch):
    identity=uuid.uuid4()
    async def verified_user(token):return identity,"tenant@example.test"
    async def verified_claims(token):return identity,{"amr":[{"method":"oauth"}],"aal":"aal1"}
    monkeypatch.setattr("app.services.supabase_onboarding.verify_supabase_user",verified_user)
    monkeypatch.setattr("app.services.supabase_onboarding.verified_session_claims",verified_claims)
    payload={"name":"Test Name","phone":"9876543210","role":"landlord","legal_version":"2026-12-17.1","legal_accepted":True}
    assert (await client.post("/api/v1/auth/supabase/onboard",headers=bearer("mock"),json=payload)).status_code==403
    payload["role"]="admin"
    assert (await client.post("/api/v1/auth/supabase/onboard",headers=bearer("mock"),json=payload)).status_code==422
    payload["role"]="tenant"
    first=await client.post("/api/v1/auth/supabase/onboard",headers=bearer("mock"),json=payload);assert first.status_code==201,first.text
    again=await client.post("/api/v1/auth/supabase/onboard",headers=bearer("mock"),json=payload);assert again.json()["id"]==first.json()["id"]

@pytest.mark.asyncio
async def test_shared_rate_limit(db_session):
    await rate_limit(db_session,"test","identity",2)
    await rate_limit(db_session,"test","identity",2)
    with pytest.raises(HTTPException) as exc:
        await rate_limit(db_session,"test","identity",2)
    assert exc.value.status_code==429

@pytest.mark.asyncio
async def test_verified_claims_reject_expiry_audience_issuer(monkeypatch):
    identity=uuid.uuid4();monkeypatch.setattr(settings,"SUPABASE_URL","https://example.supabase.co")
    async def verified_user(token):return identity,"user@example.test"
    monkeypatch.setattr(supabase_auth,"verify_supabase_user",verified_user)
    # Remote signature/identity validation is mocked; local claim checks are real.
    payload={"sub":str(identity),"aud":"authenticated","iss":"https://example.supabase.co/auth/v1","role":"authenticated","exp":int((datetime.now(timezone.utc)+timedelta(minutes=10)).timestamp())}
    for invalid in [{"aud":"other"},{"iss":"https://bad.example/auth/v1"},{"exp":0},{"sub":str(uuid.uuid4())}]:
        with pytest.raises(HTTPException) as exc:
            await supabase_auth.verified_session_claims(jwt.encode({**payload,**invalid},"x"*32,algorithm="HS256"))
        assert exc.value.status_code==401
    assert (await supabase_auth.verified_session_claims(jwt.encode(payload,"x"*32,algorithm="HS256")))[0]==identity

@pytest.mark.asyncio
async def test_email_confirmation_is_not_application_login(client, db_session, monkeypatch):
    identity=uuid.uuid4()
    user=User(name="Tenant",phone="+919876543210",email="tenant@example.test",role=UserRole.TENANT,
              password_hash="!supabase-only",auth_user_id=identity)
    db_session.add(user);await db_session.commit()
    claims={"amr":[{"method":"otp"}],"aal":"aal1"}
    async def verified_claims(token): return identity,claims
    monkeypatch.setattr("app.utils.deps.verified_session_claims",verified_claims)
    response=await client.get("/api/v1/auth/me",headers=bearer("mock"))
    assert response.status_code==403
    claims["amr"]=[{"method":"password"}]
    response=await client.get("/api/v1/auth/me",headers=bearer("mock"))
    assert response.status_code==200
    assert response.json()["id"]==str(user.id)
