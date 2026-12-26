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


BULK = ROOT + "/bulk"
VALID_ROW = {"source_platform": "OLX India", "locality": "Kothapeta",
             "configuration": "2 BHK", "monthly_rent_inr": 7200, "listing_id": "synthetic-1"}


@pytest.mark.asyncio
async def test_bulk_preview_csv_json_atomic_duplicates_history(client, db_session, monkeypatch):
    import json
    await identity(db_session, monkeypatch)
    payload = {"format": "json", "data": json.dumps([VALID_ROW, VALID_ROW, dict(VALID_ROW, monthly_rent_inr=-1)])}
    preview = await client.post(BULK+"/preview", headers=HEADERS, json=payload)
    assert preview.status_code == 200, preview.text
    assert [r["status"] for r in preview.json()["rows"]] == ["valid", "duplicate", "invalid"]
    assert (await client.post(BULK+"/import", headers=HEADERS, json=payload)).status_code == 422
    assert await db_session.scalar(select(func.count(ExternalListing.id))) == 0
    csv = "\ufefflisting_id,source_platform,locality,configuration,monthly_rent_inr,deposit_inr,photo_credit\r\nsynthetic-1,OLX India,Kothapeta,2 BHK,7200,,Example\r\n"
    payload = {"format":"csv","data":csv}
    preview = (await client.post(BULK+"/preview", headers=HEADERS, json=payload)).json()
    assert preview["valid"] == 1 and preview["ignored_columns"] == ["photo_credit"]
    out = (await client.post(BULK+"/import", headers=HEADERS, json=payload)).json()
    assert out["created"] == 1 and out["skipped"] == 0
    changed = {"format":"json","data":json.dumps([dict(VALID_ROW, monthly_rent_inr=8000)])}
    assert (await client.post(BULK+"/import",headers=HEADERS,json=changed)).json()["skipped"] == 1
    assert (await client.get(PUBLIC)).json() == {"items":[]}
    row = (await client.get(ROOT,headers=HEADERS)).json()["items"][0]
    assert row["monthly_rent_inr"] == 7200 and row["deposit_inr"] is None and not row["rights_confirmed"]
    history = (await client.get(BULK+"/history",headers=HEADERS)).json()["items"]
    assert len(history) == 2 and sum(r["created"] for r in history) == 1


@pytest.mark.asyncio
async def test_bulk_protects_admin_and_validates_uploads(client, db_session, monkeypatch):
    import json
    actor, claims = await identity(db_session, monkeypatch)
    payload = {"format":"json","data":json.dumps([VALID_ROW])}
    assert (await client.post(BULK+"/preview",json=payload)).status_code == 401
    claims["aal"] = "aal1"
    assert (await client.post(BULK+"/import",headers=HEADERS,json=payload)).status_code == 403
    claims["aal"] = "aal2"
    for fields in ({"published":True}, {"rights_confirmed":True}, {"manager_id":str(actor.id)}, {"representative_image_url":"https://example.org/photo.jpg"}):
        bad = {"format":"json","data":json.dumps([dict(VALID_ROW,**fields)])}
        preview = await client.post(BULK+"/preview",headers=HEADERS,json=bad)
        assert preview.json()["invalid"] == 1
        assert (await client.post(BULK+"/import",headers=HEADERS,json=bad)).status_code == 422
    from app.config import settings
    public_id = f"{settings.CLOUDINARY_FOLDER}/{actor.id}/image/" + "a"*32
    url = f"https://res.cloudinary.com/{settings.CLOUDINARY_CLOUD_NAME}/image/upload/{public_id}.jpg"
    async def verify(user, asset, kind):
        assert user == actor.id and asset == public_id and kind == "image"
        return {"secure_url":url}
    monkeypatch.setattr("app.routers.external_listings.verify_upload",verify)
    payload["images"] = {"1":url}
    assert (await client.post(BULK+"/preview",headers=HEADERS,json=payload)).json()["valid"] == 1
    assert (await client.post(BULK+"/import",headers=HEADERS,json=payload)).json()["created"] == 1
    assert (await client.get(ROOT,headers=HEADERS)).json()["items"][0]["representative_image_url"] == url


@pytest.mark.asyncio
async def test_bulk_limited_and_rejects_malformed_data(client, db_session, monkeypatch):
    import json
    await identity(db_session, monkeypatch)
    for fmt, data in [("json","{}"),("json",json.dumps([VALID_ROW]*101)),("csv","locality,locality\nA,B"),("csv","source_platform,locality,configuration,monthly_rent_inr\n\"broken")]:
        assert (await client.post(BULK+"/preview",headers=HEADERS,json={"format":fmt,"data":data})).status_code == 422
