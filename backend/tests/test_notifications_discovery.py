"""Isolated integration tests, with no external provider or live payment calls."""
import json
from datetime import timedelta
from contextlib import asynccontextmanager
import httpx
import pytest
from sqlalchemy import select
from app.config import settings
from app.models.base import utc_now
from app.models.notification import Notification, PushDevice
from app.services import discovery_service, push_service
from tests.test_listing_lifecycle import signup, listing
from tests.test_property_visits import slot, book, action

BASE="/api/v1/notifications"
DISC="/api/v1/discovery"
PROP="/api/v1/properties"


async def setup(client):
    owner,_=await signup(client,"9000066601","landlord")
    tenant,_=await signup(client,"9000066602","tenant")
    other,_=await signup(client,"9000066603","tenant")
    return owner,tenant,other


async def inbox(client,headers):
    return (await client.get(BASE,headers=headers)).json()


@pytest.mark.asyncio
async def test_alert_filters_and_privacy(client):
    owner,tenant,other=await setup(client)
    assert (await client.get(BASE)).status_code==401
    assert (await client.put(BASE+"/preferences",headers=owner,json={"enabled":True})).status_code==403
    assert (await client.put(BASE+"/preferences",headers=tenant,json={"enabled":True,"neighborhood_slug":"unknown"})).status_code==422
    assert (await client.put(BASE+"/preferences",headers=tenant,json={"enabled":True,"bhk_type":"1BHK","neighborhood_slug":"masapeta","max_rent":6000})).status_code==200
    assert (await client.put(BASE+"/preferences",headers=other,json={"enabled":True,"max_rent":1000})).status_code==200
    p=(await client.post(PROP,headers=owner,json=listing())).json()
    notices=await inbox(client,tenant)
    assert notices["unread"]==1 and notices["items"][0]["kind"]=="new_listing"
    assert "phone" not in notices["items"][0] and "tenant_id" not in notices["items"][0]
    assert (await inbox(client,other))["items"]==[]
    n=notices["items"][0]["id"]
    assert (await client.post(BASE+"/"+n+"/read",headers=other)).status_code==404
    assert (await client.post(BASE+"/"+n+"/read",headers=tenant)).status_code==200
    assert (await client.get(BASE+"/unread-count",headers=tenant)).json()=={"unread":0}
    assert (await client.post(PROP+"/"+p["id"]+"/confirm-availability",headers=owner)).status_code==200
    assert len((await inbox(client,tenant))["items"])==1


@pytest.mark.asyncio
async def test_visit_and_requirement_events(client):
    owner,tenant,other=await setup(client)
    p=(await client.post(PROP,headers=owner,json=listing())).json()
    rid=(await client.post("/api/v1/rental-requirements",headers=tenant,json={
        "bhk_type":"1BHK","neighborhood_slug":"masapeta","max_rent":6000,"share_with_owners":True})).json()["id"]
    assert {n["kind"] for n in (await inbox(client,owner))["items"]}=={"rental_request"}
    path="/api/v1/rental-requirements/"+rid+"/offers"
    for _ in range(2):
        assert (await client.post(path,headers=owner,json={"property_id":p["id"]})).status_code==200
    assert [n["kind"] for n in (await inbox(client,tenant))["items"]]==["rental_offer"]
    sid=await slot(client,owner,p["id"]);bid=(await book(client,tenant,sid)).json()["id"]
    assert "visit_requested" in {n["kind"] for n in (await inbox(client,owner))["items"]}
    await action(client,owner,bid,"confirm")
    await client.delete(PROP+"/"+p["id"],headers=owner)
    assert {"visit_confirmed","visit_cancelled","rental_offer"}=={n["kind"] for n in (await inbox(client,tenant))["items"]}
    assert (await inbox(client,other))["items"]==[]


@pytest.mark.asyncio
async def test_map_returns_only_coarse_visible_coordinates(client):
    owner,tenant,other=await setup(client)
    payload=listing();payload.update(latitude=14.054321,longitude=78.754321)
    p=(await client.post(PROP,headers=owner,json=payload)).json()
    r=await client.get(DISC+"/nearby",params={"lat":14.05,"lon":78.75,"radius_km":1})
    assert r.status_code==200,r.text
    item=r.json()["items"][0]
    assert item["id"]==p["id"] and item["lat"]==14.05 and item["lon"]==78.75
    assert "full_address" not in item and "owner_id" not in item and "14.054321" not in r.text
    assert (await client.get(DISC+"/nearby",params={"lat":14.05,"lon":78.75,"max_rent":1000})).json()["items"]==[]
    assert (await client.get(DISC+"/nearby",params={"lat":12.9,"lon":77.5})).status_code==422
    await client.patch(PROP+"/"+p["id"]+"/rental-availability",headers=owner,json={"status":"rented"})
    assert (await client.get(DISC+"/nearby",params={"lat":14.05,"lon":78.75})).json()["items"]==[]


@pytest.mark.asyncio
async def test_basic_and_mocked_gemini_and_geoapify(client,monkeypatch):
    _,tenant,_=await setup(client)
    query={"query":"2BHK in Masapeta under ₹8,000"}
    assert (await client.post(DISC+"/interpret",json=query)).status_code==401
    monkeypatch.setattr(settings,"GEMINI_API_KEY","")
    r=(await client.post(DISC+"/interpret",headers=tenant,json=query)).json()
    assert r["source"]=="basic" and r["filters"]=={"neighborhood":"masapeta","bhk_type":"2BHK","max_rent":8000}
    r=(await client.post(DISC+"/interpret",headers=tenant,json={"query":"మాసాపేటలో 2BHK ౮౦౦౦ లోపు"})).json()
    assert r["filters"]["max_rent"]==8000 and r["filters"]["neighborhood"]=="masapeta"
    monkeypatch.setattr(settings,"GEOAPIFY_API_KEY","")
    assert (await client.get(DISC+"/landmarks?q=RTC",headers=tenant)).json()["source"]=="unconfigured"
    monkeypatch.setattr(settings,"GEMINI_API_KEY","test-only")
    monkeypatch.setattr(settings,"GEOAPIFY_API_KEY","test-only")
    original=httpx.AsyncClient
    mode={"value":"ok"}
    def mock(req):
        assert req.url.host in ("generativelanguage.googleapis.com","api.geoapify.com")
        if mode["value"]=="quota":
            return httpx.Response(429,json={"error":"quota"})
        if req.url.host=="generativelanguage.googleapis.com":
            assert req.headers["x-goog-api-key"]=="test-only"
            data={"bhk_type":"2BHK","max_rent":7000} if mode["value"]=="ok" else {"admin":True}
            return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":json.dumps(data)}]}}]})
        return httpx.Response(200,json={"results":[{"formatted":"RTC Bus Stand, Rayachoti","lat":14.06,"lon":78.75},
            {"formatted":"Wrong town","lat":12.9,"lon":77.5}]})
    monkeypatch.setattr(discovery_service.httpx,"AsyncClient",lambda **kw:original(transport=httpx.MockTransport(mock),**kw))
    r=(await client.post(DISC+"/interpret",headers=tenant,json=query)).json()
    assert r=={"source":"gemini","filters":{"bhk_type":"2BHK","max_rent":7000}}
    r=(await client.get(DISC+"/landmarks?q=RTC",headers=tenant)).json()
    assert r["source"]=="geoapify" and len(r["items"])==1
    mode["value"]="invalid"
    assert (await client.post(DISC+"/interpret",headers=tenant,json=query)).json()["source"]=="basic"
    mode["value"]="quota"
    assert (await client.post(DISC+"/interpret",headers=tenant,json=query)).json()["source"]=="basic"
    assert (await client.get(DISC+"/landmarks?q=RTC",headers=tenant)).json()["source"]=="unavailable"


@pytest.mark.asyncio
async def test_push_registration_worker_and_opt_out(client,db_session,monkeypatch):
    owner,tenant,other=await setup(client)
    token="fake-fcm-token-for-isolated-testing-123456"
    monkeypatch.setattr(settings,"FCM_ENABLED",False)
    assert (await client.put(BASE+"/devices",headers=tenant,json={"token":token})).status_code==503
    monkeypatch.setattr(settings,"FCM_ENABLED",True)
    monkeypatch.setattr(settings,"FIREBASE_SERVICE_ACCOUNT_JSON",'{"project_id":"fake-test-project"}')
    monkeypatch.setattr(settings,"FCM_SITE_URL","https://example.invalid")
    assert (await client.put(BASE+"/devices",headers=tenant,json={"token":token})).status_code==200
    device=await db_session.get(PushDevice,token)
    device.created_at=utc_now()-timedelta(minutes=1)
    await db_session.commit()
    await client.put(BASE+"/preferences",headers=tenant,json={"enabled":True})
    await client.post(PROP,headers=owner,json=listing())
    @asynccontextmanager
    async def session():
        yield db_session
    monkeypatch.setattr(push_service,"AsyncSessionLocal",session)
    async def fake_access(*args):
        return "fake-access"
    calls=[]
    async def fake_send(client,access,project,t,n,site):
        calls.append((t,n.kind))
        return "ok"
    monkeypatch.setattr(push_service,"access_token",fake_access)
    monkeypatch.setattr(push_service,"send",fake_send)
    assert (await push_service.dispatch_push())["processed"]==1
    assert calls==[(token,"new_listing")]
    assert (await push_service.dispatch_push())["processed"]==0
    await client.delete(BASE+"/devices/all",headers=other)
    assert await db_session.get(PushDevice,token) is not None
    await client.delete(BASE+"/devices/all",headers=tenant)
    assert await db_session.get(PushDevice,token) is None
