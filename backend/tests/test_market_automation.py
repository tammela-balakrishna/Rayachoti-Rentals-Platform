"""Isolated database, provider disabled: no external requests or live notifications."""
from datetime import timedelta
import uuid
import pytest
from sqlalchemy import select
from app.models.base import utc_now
from app.models.market_automation import DigestPreference,DigestIssue
from app.models.property_lifecycle import PropertyLifecycleEvent
from app.models.saved_property import SavedProperty
from app.models.property_visit import PropertyVisitBooking,PropertyVisitSlot
from app.services.market_automation import generate_digests
from app.services.property_lifecycle import observed_market_days
from tests.test_listing_lifecycle import signup,listing
ROOT="/api/v1/automation"

@pytest.mark.asyncio
async def test_voice_draft_and_roles(client,db_session):
    owner,_=await signup(client,"9000060511","landlord")
    tenant,_=await signup(client,"9000060512","tenant")
    payload={"text":"2BHK in Masapeta rent 8500 deposit 17000"}
    assert (await client.post(ROOT+"/voice-draft",headers=tenant,json=payload)).status_code==403
    r=await client.post(ROOT+"/voice-draft",headers=owner,json=payload)
    assert r.status_code==200,r.text
    d=r.json();assert d["source"]=="basic" and d["draft"]["rent_amount"]==8500 and d["draft"]["security_deposit"]==17000
    assert d["draft"]["title"]=="2BHK rental in Masapeta"
    assert d["draft"]["title_te"] and "furnishing" in d["missing"]
    assert (await client.get("/api/v1/properties")).json()["total"]==0
    r=await client.post(ROOT+"/voice-draft",headers=owner,json={"text":"మాసపేట 2BHK అద్దె ౮౫౦౦ డిపాజిట్ ౧౭౦౦౦"})
    assert r.json()["draft"]["rent_amount"]==8500
    from app.services.property_service import local_date
    future=(local_date(utc_now())+timedelta(days=10)).isoformat()
    r=await client.post(ROOT+"/voice-draft",headers=owner,json={"text":f"2BHK Masapeta rent 8000 deposit 0 available from {future}, car parking available, no cctv"})
    data=r.json()["draft"]
    assert data["available_from"]==future and data["security_deposit"]==0
    assert data["amenities"]=={"car_parking":True,"cctv":False}
    r=await client.post(ROOT+"/voice-draft",headers=owner,json={"text":"2BHK in Masapeta, parking, available from 1900-01-01"})
    assert "available_from" not in r.json()["draft"] and "amenities" not in r.json()["draft"]
    assert "rent_amount" in r.json()["missing"]

@pytest.mark.asyncio
async def test_digest_dedup_quiet_unsubscribe_and_privacy(client,db_session):
    owner,_=await signup(client,"9000060521","landlord")
    tenant,tid=await signup(client,"9000060522","tenant")
    other,_=await signup(client,"9000060523","tenant")
    p=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    pid=p["id"]
    assert (await client.put(ROOT+"/digest",headers=owner,json={"enabled":True})).status_code==403
    r=await client.put(ROOT+"/digest",headers=tenant,json={"enabled":True,"cadence":"daily","neighborhood_slug":"masapeta","bhk_type":"1BHK","max_rent":5000,"quiet_start":0,"quiet_end":0})
    assert r.status_code==200,r.text
    now=utc_now()+timedelta(seconds=1)
    assert await generate_digests(db_session,now)==1
    await db_session.commit()
    assert await generate_digests(db_session,now)==0
    issues=(await client.get(ROOT+"/digest/issues",headers=tenant)).json()
    assert len(issues)==1 and issues[0]["items"][0]["id"]==pid
    assert (await client.get(ROOT+"/digest/issues",headers=other)).json()==[]
    pref=await db_session.get(DigestPreference,uuid.UUID(tid));pref.next_run_at=now
    await db_session.commit()
    assert await generate_digests(db_session,now)==0
    await db_session.commit()
    # A newly confirmed cycle can appear again; rented properties disappear from old digests.
    prop_url="/api/v1/properties/"+pid+"/rental-availability"
    await client.patch(prop_url,headers=owner,json={"status":"rented"})
    assert (await client.get(ROOT+"/digest/issues",headers=tenant)).json()[0]["items"]==[]
    await client.patch(prop_url,headers=owner,json={"status":"available"})
    pref.next_run_at=now;pref.quiet_start=0;pref.quiet_end=23
    await db_session.commit()
    from datetime import datetime,timezone
    quiet=datetime.now(timezone.utc).replace(hour=4,minute=0)+timedelta(days=1)
    pref.next_run_at=quiet;await db_session.commit()
    assert await generate_digests(db_session,quiet)==0
    await db_session.commit()
    assert pref.next_run_at is not None
    assert (await client.put(ROOT+"/digest",headers=tenant,json={"enabled":False})).status_code==200
    assert await generate_digests(db_session,quiet+timedelta(days=1))==0

@pytest.mark.asyncio
async def test_visit_plan_privacy_and_observed_market_days(client,db_session):
    owner,oid=await signup(client,"9000060531","landlord")
    tenant,tid=await signup(client,"9000060532","tenant")
    other,_=await signup(client,"9000060533","tenant")
    p=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    pid=uuid.UUID(p["id"]);now=utc_now()
    db_session.add(SavedProperty(tenant_id=uuid.UUID(tid),property_id=pid))
    slot=PropertyVisitSlot(property_id=pid,owner_id=uuid.UUID(oid),starts_at=now+timedelta(days=1))
    db_session.add(slot);await db_session.flush()
    booking=PropertyVisitBooking(slot_id=slot.id,tenant_id=uuid.UUID(tid),status="confirmed")
    db_session.add(booking);await db_session.commit()
    result=(await client.get(ROOT+"/visit-plan",headers=tenant)).json()
    assert len(result["appointments"])==1 and len(result["shortlist"])==1
    assert "full_address" not in str(result) and "Private door" not in str(result)
    assert (await client.get(ROOT+"/visit-plan",headers=other)).json()["appointments"]==[]
    route={"property_ids":[str(pid),str(pid)],"mode":"walk"}
    assert (await client.post(ROOT+"/visit-route",headers=other,json=route)).status_code==404
    assert (await client.post(ROOT+"/visit-route",headers=tenant,json=route)).json()["source"]=="unavailable"
    booking.status="cancelled";await db_session.commit()
    assert (await client.get(ROOT+"/visit-plan",headers=tenant)).json()["appointments"]==[]
    # Historical records with no observed interval must not invent days on market.
    events=(await db_session.scalars(select(PropertyLifecycleEvent).where(PropertyLifecycleEvent.property_id==pid))).all()
    assert len(events)==1
    events[0].created_at=now-timedelta(days=2);events[0].market_until=now-timedelta(days=1)
    await db_session.commit()
    result=await observed_market_days(db_session,pid)
    assert result["observed_days"]==1.0

@pytest.mark.asyncio
async def test_digest_cadence_reschedules_without_duplicate_run(client,db_session):
    from app.services.property_service import aware
    tenant,tid=await signup(client,"9000060541","tenant")
    pref_payload={"enabled":True,"cadence":"weekly","quiet_start":0,"quiet_end":0}
    resp=await client.put(ROOT+"/digest",headers=tenant,json=pref_payload)
    assert resp.status_code==200,resp.text
    from datetime import datetime
    now=utc_now()
    pref=await db_session.get(DigestPreference,uuid.UUID(tid))
    pref.last_run_at=now-timedelta(hours=2)
    pref.next_run_at=pref.last_run_at+timedelta(days=7)
    await db_session.commit()
    response=await client.put(ROOT+"/digest",headers=tenant,json={**pref_payload,"cadence":"daily"})
    assert response.status_code==200,response.text
    due=aware(datetime.fromisoformat(response.json()["next_run_at"]))
    assert abs((due-(now+timedelta(hours=22))).total_seconds())<1
    res=await client.put(ROOT+"/digest",headers=tenant,json=pref_payload)
    next_due=aware(datetime.fromisoformat(res.json()["next_run_at"]))
    assert abs((next_due-(now+timedelta(days=7,hours=-2))).total_seconds())<1


@pytest.mark.asyncio
async def test_tenant_overview_only_own_records(client,db_session):
    from app.models.notification import Notification,ListingAlert
    from app.models.property_lifecycle import PropertyInterest
    from app.models.rental_requirement import RentalRequirement
    from app.services.property_service import local_date
    owner,oid=await signup(client,"9000060551","landlord")
    tenant,tid=await signup(client,"9000060552","tenant")
    other,_=await signup(client,"9000060553","tenant")
    uid=uuid.UUID(tid);now=utc_now()
    p=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    pid=uuid.UUID(p["id"])
    db_session.add_all([
        SavedProperty(tenant_id=uid,property_id=pid),
        PropertyInterest(tenant_id=uid,property_id=pid),
        RentalRequirement(tenant_id=uid,bhk_type="1BHK",max_rent=5000,expires_at=now+timedelta(days=7)),
        RentalRequirement(tenant_id=uid,bhk_type="2BHK",max_rent=9000,expires_at=now-timedelta(days=1)),
        ListingAlert(user_id=uid,enabled=True),
        Notification(user_id=uid,event_key="tenant-test",kind="new_listing",path="/"),
        Notification(user_id=uid,event_key="tenant-read",kind="new_listing",path="/",read_at=now),
    ])
    slot=PropertyVisitSlot(property_id=pid,owner_id=uuid.UUID(oid),starts_at=now+timedelta(days=1))
    db_session.add(slot);await db_session.flush()
    booking=PropertyVisitBooking(slot_id=slot.id,tenant_id=uid,status="confirmed")
    db_session.add(booking);await db_session.commit()
    await client.put(ROOT+"/digest",headers=tenant,json={"enabled":True,"cadence":"weekly"})
    endpoint=ROOT+"/tenant-overview"
    assert (await client.get(endpoint)).status_code==401
    assert (await client.get(endpoint,headers=owner)).status_code==403
    r=await client.get(endpoint,headers=tenant)
    assert r.status_code==200,r.text
    assert "no-store" in r.headers["cache-control"]
    data=r.json()
    for k in ("saved_count","open_requirements","vacancy_subscriptions","future_visits","unread_notifications"): assert data[k]==1
    assert data["listing_alerts_enabled"] and data["digest_cadence"]=="weekly"
    assert "tenant_id" not in r.text and str(uid) not in r.text
    data=(await client.get(endpoint,headers=other)).json()
    assert all(data[k]==0 for k in ("saved_count","open_requirements","vacancy_subscriptions","future_visits","unread_notifications"))
    assert not data["digest_enabled"]
    booking.status="cancelled";await db_session.commit()
    assert (await client.get(endpoint,headers=tenant)).json()["future_visits"]==0
