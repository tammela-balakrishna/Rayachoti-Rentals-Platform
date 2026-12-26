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

@pytest.mark.asyncio
async def test_admin_own_rental_and_visit_scope(client,db_session,monkeypatch):
    actor=await identity(db_session,monkeypatch)
    other=User(name="Other landlord",phone="+918000000003",role=UserRole.LANDLORD,password_hash="!supabase-only")
    db_session.add(other);await db_session.commit()
    assert (await client.post(ROOT+"/import",headers=HEADERS,json=request([row(1)],publish=True,confirm_availability=True))).status_code==200
    assert (await client.post(ROOT+"/import",headers=HEADERS,json=request([row(2)],owner_id=str(other.id),publish=True,confirm_availability=True))).status_code==200
    own=await db_session.scalar(select(Property).where(Property.owner_id==actor.id))
    foreign=await db_session.scalar(select(Property).where(Property.owner_id==other.id))
    from datetime import datetime,timezone,timedelta
    start=(datetime.now(timezone.utc)+timedelta(days=2)).replace(hour=5,minute=30,second=0,microsecond=0)
    url="/api/v1/property-visits/properties/"
    denied=await client.post(url+str(foreign.id)+"/slots",headers=HEADERS,json={"starts_at":start.isoformat()})
    assert denied.status_code==403,denied.text
    allowed=await client.post(url+str(own.id)+"/slots",headers=HEADERS,json={"starts_at":start.isoformat()})
    assert allowed.status_code in (200,201),allowed.text
    assert (await client.get("/api/v1/rental-operations/tenancies",headers=HEADERS)).status_code==200
    assert (await client.get("/api/v1/notifications",headers=HEADERS)).status_code==200

def test_exact_sample_supports_30_drafts():
    from pathlib import Path
    from app.routers.property_import import ImportRequest, parse_rows, fingerprint, test_data
    sample=Path(__file__).resolve().parents[2]/"docs/examples/native-property-test-import.json"
    rows=parse_rows(ImportRequest(format="json",content=sample.read_text()))
    assert len(rows)==30 and all(test_data(r) and not r.images for r in rows)
    assert len({fingerprint("owner",r) for r in rows})==30

@pytest.mark.asyncio
async def test_landlord_quota_failure_rolls_back_entire_batch(client,db_session,monkeypatch):
    await identity(db_session,monkeypatch)
    owner=User(name="Free landlord",phone="+918000000004",role=UserRole.LANDLORD,password_hash="!supabase-only")
    db_session.add(owner);await db_session.commit()
    response=await client.post(ROOT+"/import",headers=HEADERS,json=request([row(1),row(2)],owner_id=str(owner.id),publish=True,confirm_availability=True))
    assert response.status_code==402,response.text
    assert await db_session.scalar(select(func.count(Property.id)))==0

@pytest.mark.asyncio
async def test_real_admin_import_unknown_details_are_not_defaults(client,db_session,monkeypatch):
    actor=await identity(db_session,monkeypatch)
    listing=dict(row(),title="Managed rental in Kothapeta",security_deposit=None,
                 target_tenant=None,furnishing=None,full_address=None)
    data=request([listing],publish=True,confirm_availability=True)
    preview=await client.post(ROOT+"/preview",headers=HEADERS,json=data)
    assert preview.status_code==200,preview.text
    result=await client.post(ROOT+"/import",headers=HEADERS,json=data)
    assert result.status_code==200,result.text
    prop=await db_session.scalar(select(Property))
    assert prop.owner_id==actor.id and prop.is_active and not prop.is_verified
    assert prop.security_deposit is None and prop.full_address is None
    assert prop.target_tenant is None and prop.furnishing is None
    public=await search_properties(db_session)
    assert public.total==1 and public.items[0].security_deposit is None
    assert public.items[0].furnishing is None and public.items[0].target_tenant is None
    assert (await search_properties(db_session,max_move_in=10000)).total==0
    assert (await client.post(ROOT+"/import",headers=HEADERS,json=data)).json()["skipped"]==1


def test_owner_create_still_requires_confirmed_deposit_and_address():
    from app.schemas.property import PropertyCreate
    from pydantic import ValidationError
    with pytest.raises(ValidationError):
        PropertyCreate.model_validate(dict(row(),security_deposit=None,full_address=None))
