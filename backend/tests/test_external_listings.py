"""Replacement native importer regression; legacy data is preserved but no longer served."""
import json
import uuid
import pytest
from sqlalchemy import select, func
from app.models.property import Property
from app.models.user import User, UserRole
from app.models.legal import LegalConsent
from app.models.external_listing import ExternalListing
from app.routers.legal import VERSION
from app.services.property_service import search_properties
HEADERS={"Authorization":"Bearer native-import-test"}
ROOT="/api/v1/admin/properties"

async def identity(db, monkeypatch, role=UserRole.ADMIN, mfa=True):
    auth_id=uuid.uuid4()
    actor=User(name="Synthetic manager",email="native@example.test",phone="+918000000001",role=role,auth_user_id=auth_id,password_hash="!supabase-only")
    db.add(actor)
    await db.flush()
    db.add(LegalConsent(user_id=actor.id,version=VERSION,language="en"))
    await db.commit()
    async def verified(token):
        return auth_id,{"aal":"aal2" if mfa else "aal1","amr":[{"method":"password"}]+([{"method":"totp"}] if mfa else [])}
    monkeypatch.setattr("app.utils.deps.verified_session_claims",verified)
    return actor

def row(i=1):
    return {"title":f"Synthetic unit {i}","rent_amount":5000,"security_deposit":10000,"bhk_type":"2BHK","neighborhood":"Kothapeta","full_address":f"Synthetic address {i}"}

def request(rows, **kwargs):
    return {"format":"json","content":json.dumps(rows),"confirm_authority":True,**kwargs}

@pytest.mark.asyncio
async def test_native_import_publish_and_dedupe(client,db_session,monkeypatch):
    actor=await identity(db_session,monkeypatch)
    legacy=ExternalListing(manager_id=actor.id,source_key="legacy",source_platform="Admin collected",locality="Kothapeta",configuration="2 BHK",monthly_rent_inr=8000)
    db_session.add(legacy);await db_session.commit()
    data=request([row(1),row(2),row(1)],publish=True,confirm_availability=True)
    assert (await client.get(ROOT)).status_code==401
    preview=await client.post(ROOT+"/preview",headers=HEADERS,json=data)
    assert preview.status_code==200,preview.text
    assert [r["duplicate"] for r in preview.json()["rows"]]==[False,False,True]
    result=await client.post(ROOT+"/import",headers=HEADERS,json=data)
    assert result.status_code==200,result.text
    assert result.json()["imported"]==2 and result.json()["skipped"]==1
    assert (await client.post(ROOT+"/import",headers=HEADERS,json=data)).json()["skipped"]==3
    public=await search_properties(db_session)
    assert public.total==2 and all(not p.is_verified and p.owner_id==actor.id for p in public.items)
    assert (await client.get("/api/v1/external-listings")).status_code==404
    assert await db_session.scalar(select(func.count(ExternalListing.id)))==1
    ids=[str(r.id) for r in public.items]
    action={"ids":ids,"confirm_authority":True}
    assert (await client.post(ROOT+"/bulk",headers=HEADERS,json={**action,"action":"edit","changes":{"rent_amount":6500}})).status_code==200
    assert (await client.post(ROOT+"/bulk",headers=HEADERS,json={**action,"action":"unpublish"})).status_code==200
    assert (await search_properties(db_session)).total==0
    resp=await client.post(ROOT+"/bulk",headers=HEADERS,json={**action,"action":"publish","confirm_availability":True})
    assert resp.status_code==200,resp.text
    assert (await search_properties(db_session)).total==2
    assert len((await client.get(ROOT+"/history",headers=HEADERS)).json())==2

@pytest.mark.asyncio
async def test_invalid_and_test_rows_remain_private(client,db_session,monkeypatch):
    await identity(db_session,monkeypatch)
    for invalid in [dict(row(),rent_amount=-2),dict(row(),is_verified=True),dict(row(),images=["https://example.com/fake.jpg"])]:
        assert (await client.post(ROOT+"/import",headers=HEADERS,json=request([row(2),invalid]))).status_code==422
    assert await db_session.scalar(select(func.count(Property.id)))==0
    test=dict(row(),title="[TEST] Synthetic draft")
    assert (await client.post(ROOT+"/import",headers=HEADERS,json=request([test],publish=True,confirm_availability=True))).status_code==422
    assert (await client.post(ROOT+"/import",headers=HEADERS,json=request([test]))).status_code==200
    assert (await search_properties(db_session)).total==0

@pytest.mark.asyncio
@pytest.mark.parametrize("role,mfa",[(UserRole.TENANT,True),(UserRole.LANDLORD,True),(UserRole.ADMIN,False)])
async def test_nonadmin_or_no_mfa_denied(client,db_session,monkeypatch,role,mfa):
    await identity(db_session,monkeypatch,role,mfa)
    assert (await client.post(ROOT+"/import",headers=HEADERS,json=request([row()]))).status_code==403

@pytest.mark.asyncio
async def test_csv_template_and_other_owner(client,db_session,monkeypatch):
    await identity(db_session,monkeypatch)
    owner=User(name="Other synthetic owner",phone="+918000000002",role=UserRole.LANDLORD,password_hash="!supabase-only")
    db_session.add(owner);await db_session.commit()
    template=await client.get(ROOT+"/template?format=csv",headers=HEADERS)
    assert template.status_code==200
    result=await client.post(ROOT+"/import",headers=HEADERS,json={"format":"csv","content":template.json()["content"],"owner_id":str(owner.id),"confirm_authority":True})
    assert result.status_code==200,result.text
    assert (await db_session.scalar(select(Property))).owner_id==owner.id
