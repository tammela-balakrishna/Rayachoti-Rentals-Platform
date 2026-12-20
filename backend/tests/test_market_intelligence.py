import uuid
from datetime import timedelta
import pytest
from app.models.base import utc_now
from app.models.rental_requirement import RentalRequirement
from tests.test_listing_lifecycle import signup,listing

@pytest.mark.asyncio
async def test_passport_and_demand_privacy(client,db_session):
    owner,_=await signup(client,"9000060411","landlord")
    other,_=await signup(client,"9000060412","landlord")
    tenant,tenant_data=await signup(client,"9000060413","tenant")
    p=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    url="/api/v1/intelligence/passport/"+p["id"]
    assert (await client.put(url,headers=tenant,json={"car_parking":True})).status_code==403
    assert (await client.put(url,headers=other,json={"car_parking":True})).status_code==404
    r=await client.put(url,headers=owner,json={"water_source":"both","car_parking":True})
    assert r.status_code==200,r.text
    assert (await client.get(url)).json()["facts"]["car_parking"] is True
    assert (await client.get(url)).json()["verified_fields"]==[]
    assert (await client.put(url,headers=owner,json={"verified":True})).status_code==422
    assert (await client.get("/api/v1/intelligence/demand",headers=tenant)).status_code==403
    for i in range(3):
        r=await client.post("/api/v1/discovery/interpret",headers=tenant,json={"query":"2BHK in Masapeta"})
        assert r.status_code==200,r.text
    data=(await client.get("/api/v1/intelligence/demand",headers=owner)).json()
    assert data["privacy_minimum"]==3
    assert next(a for a in data["localities"] if a["slug"]=="masapeta")["search_requests"]==3
    assert "tenant_id" not in str(data)
    await client.patch("/api/v1/properties/"+p["id"]+"/rental-availability",headers=owner,json={"status":"rented"})
    assert (await client.get(url)).status_code==404

@pytest.mark.asyncio
async def test_verified_passport_fact_provenance(client,db_session,monkeypatch):
    from app.models.property import Property
    from app.models.field_visit import FieldVerification,FieldVerificationStatus
    from tests.test_owner_acquisition import staff_headers
    owner,oid=await signup(client,"9000060421","landlord")
    (admin,_),(agent,_),_=await staff_headers(db_session,monkeypatch)
    p=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    pid=uuid.UUID(p["id"]);url="/api/v1/intelligence/passport/"+p["id"]
    assert (await client.put(url,headers=owner,json={"car_parking":True,"water_source":"both"})).status_code==200
    inspection=FieldVerification(property_id=pid,requested_by_id=uuid.UUID(oid),status=FieldVerificationStatus.VERIFIED,completed_at=utc_now())
    db_session.add(inspection);prop=await db_session.get(Property,pid);prop.is_verified=True;await db_session.commit()
    data={"inspection_id":str(inspection.id),"fields":["car_parking","water_source"]}
    assert (await client.post(url+"/verify",headers=agent,json=data)).status_code==403
    r=await client.post(url+"/verify",headers=admin,json=data)
    assert r.status_code==200,r.text
    assert set(r.json()["verified_fields"])=={"car_parking","water_source"}
    r=await client.put(url,headers=owner,json={"car_parking":False,"water_source":"both"})
    assert r.json()["verified_fields"]==["water_source"]

@pytest.mark.asyncio
async def test_demand_map_coarse_coordinates_and_lookup(client,db_session,monkeypatch):
    from app.config import settings
    from app.models.property import Property
    from app.routers import intelligence
    owner,_=await signup(client,"9000060431","landlord")
    tenant,_=await signup(client,"9000060432","tenant")
    data=listing()
    data.update(latitude=14.05787,longitude=78.75621)
    p=(await client.post("/api/v1/properties",headers=owner,json=data)).json()
    def cell(data):
        return next(a for a in data["localities"] if a["slug"]=="masapeta")["map_position"]
    resp=await client.get("/api/v1/intelligence/demand",headers=owner)
    assert resp.status_code==200,resp.text
    assert cell(resp.json())=={"lat":14.06,"lon":78.76,"source":"public_listing_grid"}
    assert "14.05787" not in resp.text and "Private door" not in resp.text
    await client.patch("/api/v1/properties/"+p["id"]+"/rental-availability",headers=owner,json={"status":"rented"})
    assert cell((await client.get("/api/v1/intelligence/demand",headers=owner)).json()) is None
    path="/api/v1/intelligence/locality-position/masapeta"
    assert (await client.get(path,headers=tenant)).status_code==403
    assert (await client.get("/api/v1/intelligence/locality-position/unknown",headers=owner)).status_code==404
    assert (await client.get(path,headers=owner)).json()["position"] is None
    monkeypatch.setattr(settings,"GEOAPIFY_API_KEY","fake-test-key")
    async def geocode(query,*,require_formatted):
        assert query=="Masapeta" and require_formatted
        return [{"label":"Rayachoti, Andhra Pradesh","lat":14.06,"lon":78.75},
                {"label":"Masapeta, Rayachoti","lat":14.0522,"lon":78.7511}],"geoapify"
    monkeypatch.setattr(intelligence,"geocode_landmark",geocode)
    r=await client.get(path,headers=owner)
    assert r.json()=={"position":{"lat":14.05,"lon":78.75,"source":"geoapify"},"source":"geoapify"}
    async def generic(*args,**kwargs):
        return [{"label":"Rayachoti","lat":14.06,"lon":78.75}],"geoapify"
    monkeypatch.setattr(intelligence,"geocode_landmark",generic)
    assert (await client.get(path,headers=owner)).json()["position"] is None

@pytest.mark.asyncio
async def test_admin_listing_freshness_queue(client,db_session,monkeypatch):
    from tests.test_owner_acquisition import staff_headers
    from app.models.property import Property
    owner,_=await signup(client,"9000060439","landlord")
    tenant,_=await signup(client,"9000060440","tenant")
    (admin,_),(agent,_),_=await staff_headers(db_session,monkeypatch)
    p=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    endpoint="/api/v1/intelligence/listing-review"
    for h in (owner,tenant,agent):
        assert (await client.get(endpoint,headers=h)).status_code==403
    assert (await client.get(endpoint,headers=admin)).json()["items"]==[]
    prop=await db_session.get(Property,uuid.UUID(p["id"]))
    prop.availability_expires_at=utc_now()-timedelta(days=1)
    await db_session.commit()
    r=await client.get(endpoint,headers=admin)
    assert r.status_code==200,r.text
    assert r.json()["items"][0]["state"]=="confirmation_pending"
    assert "full_address" not in r.text and "Private door" not in r.text and "owner_id" not in r.text
    all_result=await client.get(endpoint+"?scope=all&limit=1",headers=admin)
    assert all_result.status_code==200
    assert all_result.json()["items"][0]["id"]==p["id"]
