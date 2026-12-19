"""Isolated availability, scheduling, authorization and state-transition regression tests."""
from datetime import datetime, timedelta, timezone
import uuid

import pytest
from app.models.property_visit import PropertyVisitSlot
from app.models.property import Property
from tests.test_listing_lifecycle import listing, signup

BASE="/api/v1/property-visits"
PROPS="/api/v1/properties"
IST=timezone(timedelta(hours=5,minutes=30))


def future(hour=10, days=1):
    return (datetime.now(IST)+timedelta(days=days)).replace(hour=hour,minute=0,second=0,microsecond=0).isoformat()


async def setup(client):
    owner,_=await signup(client,"9000055511","landlord")
    other,_=await signup(client,"9000055512","landlord")
    tenant,_=await signup(client,"9000055513","tenant")
    guest,_=await signup(client,"9000055514","tenant")
    prop=(await client.post(PROPS,headers=owner,json=listing())).json()
    assert prop.get("id")
    return owner,other,tenant,guest,prop


async def slot(client,owner,pid,time=None):
    r=await client.post(f"{BASE}/properties/{pid}/slots",headers=owner,json={"starts_at":time or future()})
    assert r.status_code==201,r.text
    return r.json()["id"]


async def book(client,tenant,sid):
    return await client.post(BASE+"/bookings",headers=tenant,json={"slot_id":sid})


async def action(client,headers,bid,value):
    return await client.patch(BASE+"/bookings/"+bid,headers=headers,json={"action":value})


@pytest.mark.asyncio
async def test_slot_rules_and_role_isolation(client):
    owner,other,tenant,guest,p=await setup(client);pid=p["id"]
    path=f"{BASE}/properties/{pid}/slots"
    assert (await client.post(path,headers=tenant,json={"starts_at":future()})).status_code==403
    assert (await client.post(path,headers=other,json={"starts_at":future()})).status_code==403
    for time in (future(8),future(10,31),future(10,-1),"2027-01-01T10:00:00",future(10,20)):
        assert (await client.post(path,headers=owner,json={"starts_at":time})).status_code in (409,422)
    sid=await slot(client,owner,pid)
    assert await slot(client,owner,pid)==sid
    r=await client.get(path)
    assert r.json()[0]["id"]==sid and "no-store" in r.headers["cache-control"]
    assert "tenant_id" not in r.text and "owner_id" not in r.text
    assert (await client.get(BASE+"/slots",headers=other)).json()==[]
    assert (await client.post(BASE+"/slots/"+sid+"/close",headers=other)).status_code==403
    assert (await book(client,owner,sid)).status_code==403
    assert (await client.post(BASE+"/bookings",json={"slot_id":sid})).status_code==401


@pytest.mark.asyncio
async def test_reserve_confirm_cancel_and_rebook(client):
    owner,other,tenant,guest,p=await setup(client);pid=p["id"]
    sid=await slot(client,owner,pid)
    sid2=await slot(client,owner,pid,future(11))
    res=await book(client,tenant,sid)
    assert res.status_code==201,res.text
    b=res.json();bid=b["id"]
    assert b["status"]=="pending"
    assert (await book(client,tenant,sid)).json()["id"]==bid
    assert (await book(client,guest,sid)).status_code==409
    assert (await book(client,tenant,sid2)).status_code==409
    assert (await action(client,tenant,bid,"confirm")).status_code==409
    assert (await action(client,other,bid,"confirm")).status_code==404
    assert (await client.get(BASE+"/bookings",headers=guest)).json()["items"]==[]
    assert (await client.get(BASE+"/bookings",headers=other)).json()["items"]==[]
    owner_b=(await client.get(BASE+"/bookings",headers=owner)).json()["items"][0]
    assert owner_b["tenant_name"]=="Local Review"
    assert "phone" not in owner_b and "full_address" not in owner_b and "email" not in owner_b
    assert (await action(client,owner,bid,"complete")).status_code==409
    assert (await action(client,owner,bid,"confirm")).json()["status"]=="confirmed"
    assert (await action(client,tenant,bid,"cancel")).json()["status"]=="cancelled"
    new=await book(client,guest,sid)
    assert new.status_code==201 and new.json()["id"]!=bid
    assert (await action(client,owner,new.json()["id"],"reject")).json()["status"]=="rejected"
    assert (await client.get(f"{BASE}/properties/{pid}/slots")).json()[0]["id"]==sid


@pytest.mark.asyncio
async def test_rented_hidden_and_visits_cancelled(client):
    owner,other,tenant,guest,p=await setup(client);pid=p["id"]
    path=PROPS+"/"+pid
    sid=await slot(client,owner,pid)
    bid=(await book(client,tenant,sid)).json()["id"]
    await action(client,owner,bid,"confirm")
    assert (await client.put("/api/v1/saved-properties/"+pid,headers=tenant)).status_code==200
    assert (await client.patch(path+"/rental-availability",headers=other,json={"status":"rented"})).status_code==403
    r=await client.patch(path+"/rental-availability",headers=owner,json={"status":"rented"})
    assert r.status_code==200,r.text
    assert r.json()["rental_status"]=="rented" and not r.json()["is_active"]
    assert (await client.get(path)).status_code==404
    assert (await client.get(PROPS)).json()["total"]==0
    assert (await client.get("/api/v1/saved-properties",headers=tenant)).json()[0]["property"] is None
    assert (await client.get(f"{BASE}/properties/{pid}/slots")).json()==[]
    history=(await client.get(BASE+"/bookings",headers=tenant)).json()["items"][0]
    assert history["status"]=="cancelled" and history["title"] is None
    assert (await client.post(path+"/confirm-availability",headers=owner)).status_code==409
    assert (await client.patch(path,headers=owner,json={"is_active":True})).status_code==409
    tomorrow=(datetime.now(IST)+timedelta(days=1)).date().isoformat()
    r=await client.patch(path+"/rental-availability",headers=owner,json={"status":"available","available_from":tomorrow})
    assert r.status_code==200 and r.json()["id"]==pid
    assert (await client.get(path)).json()["available_from"]==tomorrow
    assert (await client.get(f"{BASE}/properties/{pid}/slots")).json()==[]
    assert await slot(client,owner,pid)==sid
    assert (await book(client,guest,sid)).status_code==201
    assert (await client.delete(path,headers=owner)).status_code==200
    assert (await client.get(BASE+"/bookings",headers=guest)).json()["items"][0]["status"]=="cancelled"


@pytest.mark.asyncio
async def test_close_and_mark_completed(client,db_session):
    owner,other,tenant,guest,p=await setup(client);pid=p["id"]
    sid=await slot(client,owner,pid)
    bid=(await book(client,tenant,sid)).json()["id"]
    assert (await client.post(BASE+"/slots/"+sid+"/close",headers=owner)).status_code==200
    assert (await client.get(BASE+"/bookings",headers=tenant)).json()["items"][0]["status"]=="cancelled"
    assert (await book(client,guest,sid)).status_code==409
    assert await slot(client,owner,pid)==sid
    bid=(await book(client,tenant,sid)).json()["id"]
    assert (await action(client,owner,bid,"confirm")).status_code==200
    s=await db_session.get(PropertyVisitSlot,uuid.UUID(sid))
    s.starts_at=datetime.now(timezone.utc)-timedelta(hours=2)
    await db_session.commit()
    assert (await action(client,tenant,bid,"cancel")).status_code==409
    assert (await action(client,owner,bid,"complete")).json()["status"]=="completed"


@pytest.mark.asyncio
async def test_conflict_across_properties_and_listing_expiration(client,db_session):
    owner,other,tenant,guest,p=await setup(client)
    second=(await client.post(PROPS,headers=other,json=listing())).json()
    sid=await slot(client,owner,p["id"])
    sid2=await slot(client,other,second["id"])
    bid=(await book(client,tenant,sid)).json()["id"]
    assert (await book(client,tenant,sid2)).status_code==409
    prop=await db_session.get(Property,uuid.UUID(p["id"]))
    prop.availability_expires_at=datetime.now(timezone.utc)-timedelta(minutes=1)
    await db_session.commit()
    assert (await action(client,owner,bid,"confirm")).status_code==409
    assert (await client.get(BASE+"/bookings",headers=tenant)).json()["items"][0]["status"]=="unavailable"
    assert (await action(client,tenant,bid,"cancel")).status_code==200


@pytest.mark.asyncio
async def test_owner_cannot_offer_two_properties_at_same_time(client,db_session):
    from app.models.property import PlanTier
    owner,other,tenant,guest,p=await setup(client)
    first=await db_session.get(Property,uuid.UUID(p["id"]))
    first.plan_tier=PlanTier.BOOST
    await db_session.commit()
    second=await client.post(PROPS,headers=owner,json=listing())
    assert second.status_code==201
    await slot(client,owner,p["id"])
    r=await client.post(f"{BASE}/properties/{second.json()['id']}/slots",headers=owner,json={"starts_at":future()})
    assert r.status_code==409
