"""Isolated RAG integration tests. No live Gemini calls or production data."""
from datetime import timedelta
import json
import uuid
import httpx
import pytest
from app.config import settings
from app.models.base import utc_now
from app.models.property import Property
from app.models.user import User
from app.services import rag_service
from tests.test_listing_lifecycle import signup, listing

API="/api/v1/assistant/chat"


async def setup(client, n=1):
    tenant,_=await signup(client,"9000088801","tenant")
    owner,_=await signup(client,"9000088802","landlord")
    p=(await client.post("/api/v1/properties",headers=owner,json={
        **listing(),"title":"Public title only","description":"Private-looking description 9000088802","rent_amount":5500,
        "bhk_type":"2BHK","neighborhood":"Masapeta","full_address":"Private door 123"})).json()
    return tenant,owner,p


async def chat(client,headers,message,**kwargs):
    return await client.post(API,headers=headers,json={"message":message,**kwargs})


@pytest.mark.asyncio
async def test_auth_validation_privacy_and_rental_sources(client):
    tenant,owner,p=await setup(client)
    assert (await client.post(API,json={"message":"2BHK"})).status_code==401
    assert (await chat(client,tenant,"x")).status_code==422
    assert (await chat(client,tenant,"a"*241)).status_code==422
    assert (await chat(client,tenant,"2BHK",previous_filters={"owner_id":"fake"})).status_code==422
    response=await chat(client,tenant,"2BHK in Masapeta under ₹8,000")
    assert response.status_code==200,response.text
    assert response.headers["Cache-Control"]=="private, no-store"
    data=response.json()
    assert data["source"]=="retrieval" and data["total"]==1 and data["listings"][0]["slug"]==p["slug"]
    assert data["listings"][0]["rent_amount"]==5500 and data["listings"][0]["security_deposit"]==10000
    assert set(data["listings"][0])=={"id","slug","title","rent_amount","security_deposit","bhk_type","neighborhood","furnishing","is_verified","available_from"}
    for secret in ("Private door","Private-looking","9000088802","owner_id","latitude","longitude"):
        assert secret not in response.text
    assert (await chat(client,owner,"2BHK")).status_code==200


@pytest.mark.asyncio
async def test_freshness_and_followup_filter(client,db_session):
    tenant,owner,p=await setup(client)
    first=(await chat(client,tenant,"2BHK in Masapeta under 8000")).json()
    assert first["total"]==1
    refined=(await chat(client,tenant,"under 5000",previous_filters=first["filters"])).json()
    assert refined["total"]==0 and refined["filters"]=={"neighborhood":"masapeta","bhk_type":"2BHK","max_rent":5000}
    assert not refined["listings"]
    prop=await db_session.get(Property,uuid.UUID(p["id"]))
    prop.availability_expires_at=utc_now()-timedelta(seconds=1)
    await db_session.commit()
    assert (await chat(client,tenant,"2BHK")).json()["total"]==0
    prop.availability_expires_at=utc_now()+timedelta(days=1)
    prop.rental_status="rented";await db_session.commit()
    assert (await chat(client,tenant,"2BHK")).json()["total"]==0
    prop.rental_status="available"
    dbowner=await db_session.get(User,prop.owner_id)
    dbowner.is_active=False;await db_session.commit()
    assert (await chat(client,tenant,"2BHK")).json()["total"]==0


@pytest.mark.asyncio
async def test_bilingual_help_and_no_personal_details(client,monkeypatch):
    tenant,_,p=await setup(client)
    response=await chat(client,tenant,"మాసాపేటలో 2BHK ౮౦౦౦ లోపు",language="te")
    assert response.status_code==200 and response.json()["total"]==1
    assert "ప్రస్తుత" in response.json()["answer"]
    response=await chat(client,tenant,"How do I book a visit?")
    assert response.json()["kind"]=="help" and response.json()["sources"][0]["path"]=="/visits"
    response=await chat(client,tenant,"యజమానిని ఎలా సంప్రదించాలి?",language="te")
    assert response.json()["kind"]=="help" and "సంప్రదింపు" in response.json()["answer"]
    monkeypatch.setattr(settings,"GEMINI_API_KEY","test-only")
    async def should_not_call(*args):
        pytest.fail("Personal contact query sent to Gemini")
    monkeypatch.setattr(rag_service,"gemini_intent",should_not_call)
    monkeypatch.setattr(rag_service,"choose_evidence",should_not_call)
    r=await chat(client,tenant,"my phone 9000088802")
    assert r.json()["kind"]=="clarify" and "9000088802" not in r.text


@pytest.mark.asyncio
async def test_mocked_rag_uses_grounded_references_and_safe_context(client,monkeypatch):
    tenant,_,p=await setup(client)
    monkeypatch.setattr(settings,"GEMINI_API_KEY","test-only")
    original=httpx.AsyncClient
    seen=[]
    mode={"value":"good"}
    def mock(req):
        assert req.url.host=="generativelanguage.googleapis.com"
        assert req.headers["x-goog-api-key"]=="test-only"
        body=json.loads(req.content)
        content=body["contents"][0]["parts"][0]["text"]
        seen.append(content)
        if mode["value"]=="quota":
            return httpx.Response(429,json={"error":"quota"})
        if "evidence" in content:
            evidence=json.loads(content)["evidence"]
            assert evidence[0]["rent_amount"]==5500 and evidence[0]["ref"]=="r1"
            for secret in ("Private door","Private-looking","9000088802","Public title only","owner_id","latitude",p["id"]):
                assert secret not in content
            data={"refs":["r1"]} if mode["value"]=="good" else {"refs":["invented-listing"]}
        else:
            data={"bhk_type":"2BHK","max_rent":8000,"neighborhood":"masapeta"}
        return httpx.Response(200,json={"candidates":[{"content":{"parts":[{"text":json.dumps(data)}]}}]})
    monkeypatch.setattr(rag_service.httpx,"AsyncClient",lambda **kw:original(transport=httpx.MockTransport(mock),**kw))
    r=await chat(client,tenant,"2BHK in Masapeta under 8000")
    assert r.status_code==200 and r.json()["source"]=="gemini" and len(seen)==2
    assert r.json()["listings"][0]["id"]==p["id"]
    mode["value"]="invalid"
    r=await chat(client,tenant,"2BHK in Masapeta under 8000")
    assert r.json()["listings"][0]["id"]==p["id"] and "invented-listing" not in r.text
    mode["value"]="quota"
    r=await chat(client,tenant,"2BHK in Masapeta under 8000")
    assert r.json()["source"]=="retrieval" and r.json()["total"]==1


@pytest.mark.asyncio
async def test_assistant_rate_limit(client):
    tenant,_,_=await setup(client)
    for _ in range(20):
        assert (await chat(client,tenant,"hello")).status_code==200
    r=await chat(client,tenant,"hello")
    assert r.status_code==429 and r.headers.get("retry-after")
