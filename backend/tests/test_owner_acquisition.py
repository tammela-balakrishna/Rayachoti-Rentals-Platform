import uuid
import pytest
from app.models.user import User, UserRole
from app.utils.security import hash_password
from tests.test_listing_lifecycle import signup, listing

ROOT="/api/v1/market"


async def staff_headers(db, monkeypatch):
    users={}
    for role in (UserRole.ADMIN, UserRole.FIELD_AGENT, UserRole.FIELD_AGENT):
        user=User(name="Staff",phone="+91"+str(9000000000+len(users)+300),password_hash=hash_password("mock-only"),role=role,auth_user_id=uuid.uuid4())
        db.add(user);users[f"staff-{len(users)}"]=user
    await db.commit()
    async def verified(token):
        return users[token].auth_user_id, {"amr":[{"method":"password"},{"method":"totp"}],"aal":"aal2"}
    original=__import__("app.utils.deps",fromlist=["verified_session_claims"]).verified_session_claims
    async def check(token):
        return await verified(token) if token in users else await original(token)
    monkeypatch.setattr("app.utils.deps.verified_session_claims",check)
    return [(dict(Authorization="Bearer "+k),u.id) for k,u in users.items()]


@pytest.mark.asyncio
async def test_permanent_qr_relist_and_privacy(client,db_session):
    owner,_=await signup(client,"9000060301","landlord")
    tenant,_=await signup(client,"9000060302","tenant")
    prop=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    pid=prop["id"]
    path=f"{ROOT}/properties/{pid}/qr"
    r=await client.get(path,headers=owner)
    assert r.status_code==200,r.text
    qr=r.json()
    assert qr["url"].endswith("/p/"+pid) and len(qr["matrix"])>=21
    assert (await client.get(path,headers=tenant)).status_code==403
    status=(await client.get(f"{ROOT}/qr/{pid}")).json()
    assert status["state"]=="available_now" and "latitude" not in status
    assert (await client.post(f"{ROOT}/qr/{pid}/scan")).status_code==200
    await client.patch(f"/api/v1/properties/{pid}/rental-availability",headers=owner,json={"status":"rented"})
    status=(await client.get(f"{ROOT}/qr/{pid}")).json()
    assert status["state"]=="rented" and status["title"] is None and status["property_path"] is None
    await client.patch(f"/api/v1/properties/{pid}/rental-availability",headers=owner,json={"status":"available"})
    later=(await client.get(path,headers=owner)).json()
    assert later["url"]==qr["url"] and later["matrix"]==qr["matrix"] and later["scans_30d"]==1


@pytest.mark.asyncio
async def test_community_private_workflow(client,db_session,monkeypatch):
    reporter,_=await signup(client,"9000060311","tenant")
    other,_=await signup(client,"9000060312","tenant")
    owner,owner_id=await signup(client,"9000060313","landlord")
    (admin,_),(agent,agent_id),(outsider,_)=await staff_headers(db_session,monkeypatch)
    data={"neighborhood_slug":"masapeta","landmark":"Near the public school","bhk_type":"1BHK"}
    r=await client.post(ROOT+"/reports",headers=reporter,json=data)
    assert r.status_code==201,r.text
    rid=r.json()["id"]; path=ROOT+"/reports/"+rid
    assert (await client.post(ROOT+"/reports",headers=other,json=data)).status_code==409
    assert (await client.get(ROOT+"/reports",headers=other)).json()["items"]==[]
    assert (await client.get(ROOT+"/reports",headers=agent)).json()["items"]==[]
    assert (await client.patch(path,headers=admin,json={"action":"approve"})).status_code==409
    assert (await client.patch(path,headers=admin,json={"action":"assign","agent_id":str(agent_id)})).status_code==200
    assert (await client.patch(path,headers=outsider,json={"action":"contacted"})).status_code==404
    assert (await client.patch(path,headers=agent,json={"action":"contacted","owner_id":owner_id})).status_code==200
    assert (await client.patch(path,headers=admin,json={"action":"approve"})).status_code==409
    assert (await client.post(path+"/consent",headers=other,json={"accepted":True})).status_code==403
    wrong_owner,_=await signup(client,"9000060314","landlord")
    assert (await client.post(path+"/consent",headers=wrong_owner,json={"accepted":True})).status_code==404
    assert (await client.post(path+"/consent",headers=owner,json={"accepted":True})).status_code==200
    assert (await client.patch(path,headers=agent,json={"action":"approve"})).status_code==403
    assert (await client.patch(path,headers=admin,json={"action":"approve"})).status_code==200
    assert (await client.get("/api/v1/properties")).json()["total"]==0
    prop=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    attach=await client.post(path+"/attach",headers=owner,json={"property_id":prop["id"]})
    assert attach.status_code==200,attach.text
    assert attach.json()["status"]=="listed"
    assert (await client.post(path+"/abuse",headers=reporter,json={"reason":"Needs reinspection"})).status_code==200
    assert (await client.get(path+"/audit",headers=agent)).status_code==200
    assert (await client.get(path+"/photo",headers=other)).status_code==404
