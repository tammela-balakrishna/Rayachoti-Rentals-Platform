"""Admin-only import, isolation, publishing and missing data regression."""
import uuid
import pytest
from sqlalchemy import select, func
from app.models.external_listing import ExternalListing
from app.models.property import Property
from app.models.user import User, UserRole
HEADERS = {"Authorization": "Bearer external-listing-test-session"}

async def identity(db, monkeypatch, role=UserRole.ADMIN, mfa=True):
    auth_id = uuid.uuid4()
    actor = User(name="Synthetic external listing manager", email="external@example.test", phone="+918000000001", role=role, auth_user_id=auth_id, password_hash="!supabase-only")
    db.add(actor)
    await db.commit()
    claims = {"aal": "aal2" if mfa else "aal1", "amr":[{"method":"password"}] + ([{"method":"totp"}] if mfa else [])}
    async def verified(token):
        assert token == "external-listing-test-session"
        return auth_id, claims
    monkeypatch.setattr("app.utils.deps.verified_session_claims", verified)
    return actor, claims

ROOT = "/api/v1/admin/external-listings"
PUBLIC = "/api/v1/external-listings"


@pytest.mark.asyncio
async def test_import_is_idempotent_private_and_preserves_real_inventory(client, db_session, monkeypatch):
    actor, claims = await identity(db_session, monkeypatch)
    assert (await client.get(ROOT)).status_code == 401
    assert (await client.post(ROOT+"/import", headers=HEADERS)).json() == {"created":15,"skipped":0}
    assert (await client.get(PUBLIC)).json() == {"items":[]}
    rows = (await client.get(ROOT, headers=HEADERS)).json()["items"]
    assert len(rows)==15 and all(r["manager_id"]==str(actor.id) and not r["published"] for r in rows)
    assert sum(r["deposit_inr"] is None for r in rows)==12
    assert sum(r["area_sqft"] is None for r in rows)==3
    assert await db_session.scalar(select(func.count(Property.id)))==0
    row=next(r for r in rows if r["source_key"].endswith("R-01"))
    payload={k:v for k,v in row.items() if k not in ("id","source_key","manager_id")}
    payload["monthly_rent_inr"]=5100
    resp=await client.put(ROOT+"/"+row["id"],headers=HEADERS,json=payload)
    assert resp.status_code==200,resp.text
    assert (await client.post(ROOT+"/import",headers=HEADERS)).json()=={"created":0,"skipped":15}
    assert (await db_session.scalar(select(ExternalListing).where(ExternalListing.id==uuid.UUID(row["id"])))).monthly_rent_inr==5100
    payload["published"]=True
    assert (await client.put(ROOT+"/"+row["id"],headers=HEADERS,json=payload)).status_code==422
    payload.update(rights_confirmed=True,source_url="https://example.org/listing/123")
    assert (await client.put(ROOT+"/"+row["id"],headers=HEADERS,json=payload)).status_code==422
    payload["source_url"]="https://www.olx.in/item/example-test"
    assert (await client.put(ROOT+"/"+row["id"],headers=HEADERS,json=payload)).status_code==200
    public=(await client.get(PUBLIC)).json()["items"]
    assert len(public)==1 and public[0]["monthly_rent_inr"]==5100
    assert "manager_id" not in public[0] and "rights_confirmed" not in public[0]
    payload["published"]=False
    assert (await client.put(ROOT+"/"+row["id"],headers=HEADERS,json=payload)).status_code==200
    assert (await client.get(PUBLIC)).json()=={"items":[]}
    claims["aal"]="aal1"
    assert (await client.get(ROOT,headers=HEADERS)).status_code==403


@pytest.mark.asyncio
@pytest.mark.parametrize("role",[UserRole.TENANT,UserRole.LANDLORD,UserRole.FIELD_AGENT])
async def test_nonadmin_cannot_import(client,db_session,monkeypatch,role):
    await identity(db_session,monkeypatch,role,False)
    assert (await client.post(ROOT+"/import",headers=HEADERS)).status_code==403
    assert (await client.get(ROOT,headers=HEADERS)).status_code==403


@pytest.mark.asyncio
async def test_arbitrary_image_rejected(client,db_session,monkeypatch):
    await identity(db_session,monkeypatch)
    data={"source_platform":"OLX India","locality":"Kothapeta","configuration":"2 BHK","monthly_rent_inr":7000,"representative_image_url":"https://example.com/photo.jpg"}
    assert (await client.post(ROOT,headers=HEADERS,json=data)).status_code==422
