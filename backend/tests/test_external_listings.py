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
async def test_bulk_publish_is_atomic_and_preserves_real_inventory(client, db_session, monkeypatch):
    import json
    actor, claims = await identity(db_session, monkeypatch)
    assert (await client.get(ROOT)).status_code == 401
    assert (await client.post(ROOT+"/import", headers=HEADERS)).status_code in (404, 405)
    data = [{"listing_id": f"synthetic-{i}", "locality": "Kothapeta",
             "configuration": "2 BHK", "monthly_rent_inr": 5000+i}
            for i in range(15)]
    payload = {"format": "json", "data": json.dumps(data), "publish": True}
    assert (await client.post(BULK+"/import", headers=HEADERS, json=payload)).status_code == 422
    assert await db_session.scalar(select(func.count(ExternalListing.id))) == 0
    payload["confirm_rights"] = True
    preview = await client.post(BULK+"/preview", headers=HEADERS, json=payload)
    assert preview.status_code == 200 and preview.json()["valid"] == 15
    assert await db_session.scalar(select(func.count(ExternalListing.id))) == 0
    response = await client.post(BULK+"/import", headers=HEADERS, json=payload)
    assert response.status_code == 200, response.text
    assert response.json()["created"] == response.json()["published"] == 15
    assert (await client.post(BULK+"/import", headers=HEADERS, json=payload)).json()["skipped"] == 15
    public = (await client.get(PUBLIC)).json()["items"]
    assert len(public) == 15 and all(r["source_url"] is None for r in public)
    assert all("manager_id" not in r and "rights_confirmed" not in r for r in public)
    rows = (await client.get(ROOT, headers=HEADERS)).json()["items"]
    assert all(r["manager_id"] == str(actor.id) and r["published"] for r in rows)
    assert await db_session.scalar(select(func.count(Property.id))) == 0
    selected = [r["id"] for r in rows]
    assert (await client.post(BULK+"/publish", headers=HEADERS, json={"ids":selected,"publish":False})).json()["updated"] == 15
    assert (await client.get(PUBLIC)).json() == {"items":[]}
    assert (await client.post(BULK+"/publish", headers=HEADERS, json={"ids":selected,"publish":True})).status_code == 422
    assert (await client.post(BULK+"/publish", headers=HEADERS, json={"ids":selected+[str(uuid.uuid4())],"publish":True,"confirm_rights":True})).status_code == 404
    assert (await client.get(PUBLIC)).json() == {"items":[]}
    assert (await client.post(BULK+"/publish", headers=HEADERS, json={"ids":selected,"publish":True,"confirm_rights":True})).json()["updated"] == 15
    assert len((await client.get(PUBLIC)).json()["items"]) == 15
    claims["aal"] = "aal1"
    assert (await client.post(BULK+"/publish", headers=HEADERS, json={"ids":selected,"publish":False})).status_code == 403


@pytest.mark.asyncio
@pytest.mark.parametrize("role",[UserRole.TENANT,UserRole.LANDLORD,UserRole.FIELD_AGENT])
async def test_nonadmin_cannot_import(client,db_session,monkeypatch,role):
    await identity(db_session,monkeypatch,role,False)
    assert (await client.post(BULK+"/import",headers=HEADERS,json={"format":"json","data":"[]"})).status_code==403
    assert (await client.post(BULK+"/publish",headers=HEADERS,json={"ids":[str(uuid.uuid4())],"publish":False})).status_code==403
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

@pytest.mark.asyncio
async def test_bulk_publish_rejects_invalid_rows_and_source_links(client, db_session, monkeypatch):
    import json
    await identity(db_session, monkeypatch)
    rows = [VALID_ROW, dict(VALID_ROW, listing_id="other", source_url="https://example.org/listing/123")]
    payload = {"format":"json", "data":json.dumps(rows), "publish":True, "confirm_rights":True}
    assert (await client.post(BULK+"/import", headers=HEADERS, json=payload)).status_code == 422
    assert await db_session.scalar(select(func.count(ExternalListing.id))) == 0
    payload["data"] = json.dumps([VALID_ROW])
    result = await client.post(BULK+"/import",headers=HEADERS,json=payload)
    assert result.json()["created"] == 1
    existing = (await client.get(ROOT,headers=HEADERS)).json()["items"][0]
    manual = {k:v for k,v in existing.items() if k not in ("id","source_key","manager_id")}
    manual["rights_confirmed"] = False
    assert (await client.put(ROOT+"/"+existing["id"],headers=HEADERS,json=manual)).status_code == 422
    manual["rights_confirmed"] = True
    manual["source_url"] = "https://www.olx.in/item/example-test"
    assert (await client.put(ROOT+"/"+existing["id"],headers=HEADERS,json=manual)).status_code == 200


@pytest.mark.asyncio
async def test_csv_direct_publish_without_source_or_individual_review(client, db_session, monkeypatch):
    await identity(db_session, monkeypatch)
    payload = {"format":"csv", "data":"locality,configuration,monthly_rent_inr\nKothapeta,1 BHK,5500\nMasapeta,2 BHK,7500\n",
               "publish":True, "confirm_rights":True}
    # No preview or individual edits are needed.
    out = await client.post(BULK+"/import",headers=HEADERS,json=payload)
    assert out.status_code == 200, out.text
    assert out.json()["published"] == 2
    assert all(row["source_platform"]=="Admin collected" for row in (await client.get(PUBLIC)).json()["items"])
