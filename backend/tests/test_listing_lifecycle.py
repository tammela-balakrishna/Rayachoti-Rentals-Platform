"""Regression tests against isolated SQLite; no live payment or user data."""
from datetime import datetime, timedelta, timezone
import uuid

import pytest
from sqlalchemy import select, func
from app.models.user import User, UserRole
from app.models.property import Property, PlanTier
from app.models.inquiry import PropertyInquiry
from app.models.legal import LegalConsent
from app.utils.security import hash_password

async def signup(client, phone, role):
    response = await client.post("/api/v1/auth/signup",json={"name":"Local Review","phone":phone,"password":"password123","role":role,"legal_version":"2026-12-17.1","legal_accepted":True})
    assert response.status_code == 201
    return {"Authorization":"Bearer "+response.json()["access_token"]}, response.json()["user"]["id"]

def listing(**changes):
    return dict(title="Local rental listing",rent_amount=5000,security_deposit=10000,bhk_type="1BHK",
                neighborhood="Masapeta",full_address="Private door 123",latitude=14.05,longitude=78.75,**changes)

@pytest.mark.asyncio
async def test_public_listing_lifecycle_media_privacy_and_count(client,db_session):
    owner, _ = await signup(client,"9000044401","landlord")
    tenant, _ = await signup(client,"9000044402","tenant")
    assert (await client.post("/api/v1/properties",headers=owner,json=listing(images=["/a.jpg"]*6))).status_code == 422
    assert (await client.post("/api/v1/properties",headers=owner,json=listing(video_url="/video.mp4"))).status_code == 422
    response = await client.post("/api/v1/properties",headers=owner,json=listing())
    assert response.status_code == 201
    data=response.json()
    assert data["availability_confirmed_at"] and data["availability_expires_at"] and data["plan_expires_at"]
    pid=data["id"]; path="/api/v1/properties/"+pid
    prop=await db_session.get(Property,uuid.UUID(pid))
    assert (await client.patch(path,headers=owner,json={"images":["/a.jpg"]*6})).status_code == 422
    search=(await client.get("/api/v1/properties")).json()
    assert (search["total"],search["verified_total"])==(1,0)
    public=(await client.get(path,params={"track_view":False})).json()
    assert "full_address" not in public and "latitude" not in public and "longitude" not in public
    assert (await client.get(path)).json()["view_count"]==1
    assert (await client.get(path,params={"track_view":False})).json()["view_count"]==1
    mine=(await client.get("/api/v1/properties/me/listings",headers=owner)).json()[0]
    assert mine["full_address"]=="Private door 123"
    prop.availability_expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    await db_session.commit()
    assert (await client.get("/api/v1/properties")).json()["total"]==0
    assert (await client.get(path)).status_code==404
    assert (await client.post(path+"/reveal-contact",headers=tenant,json={})).status_code==404
    assert (await client.post(path+"/confirm-availability",headers=owner)).status_code==200
    prop.plan_expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    await db_session.commit()
    assert (await client.get(path)).status_code==404
    # Renewal is explicit, restores a free window, and preserves ID.
    assert (await client.post(path+"/confirm-availability",headers=owner)).json()["id"]==pid

@pytest.mark.asyncio
async def test_suspension_preserves_records_blocks_login_and_hides_listings(client,db_session,monkeypatch):
    owner, oid = await signup(client,"9000044403","landlord")
    tenant, _ = await signup(client,"9000044404","tenant")
    prop=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    assert (await client.post("/api/v1/properties/"+prop["id"]+"/reveal-contact",headers=tenant,json={})).status_code==200
    admin=User(name="Review admin",phone="+919000044405",password_hash=hash_password("mock-only"),role=UserRole.ADMIN,auth_user_id=uuid.uuid4())
    db_session.add(admin);await db_session.commit()
    async def verified(token):
        assert token=="mock-admin"
        return admin.auth_user_id,{"amr":[{"method":"password"},{"method":"totp"}],"aal":"aal2"}
    monkeypatch.setattr("app.utils.deps.verified_session_claims",verified)
    headers={"Authorization":"Bearer mock-admin"}
    path="/api/v1/admin/users/"+oid
    assert (await client.delete(path,headers=headers)).json()["status"]=="suspended"
    assert (await client.get("/api/v1/auth/me",headers=owner)).status_code==403
    assert (await client.get("/api/v1/properties")).json()["total"]==0
    assert (await db_session.get(User,uuid.UUID(oid))).is_active is False
    assert await db_session.get(Property,uuid.UUID(prop["id"]))
    assert (await db_session.execute(select(func.count(PropertyInquiry.id)))).scalar()==1
    assert (await db_session.execute(select(func.count(LegalConsent.id)))).scalar()==2
    assert (await client.patch(path,headers=headers,json={"is_active":True})).status_code==200
    assert (await client.get("/api/v1/properties")).json()["total"]==1

def test_lifecycle_migration_preserves_ids_payments_and_original_expiry():
    import importlib.util
    from pathlib import Path
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path=Path(__file__).resolve().parents[1]/"alembic/versions/20261219_0006_listing_lifecycle.py"
    spec=importlib.util.spec_from_file_location("listing_lifecycle_migration",path)
    migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    engine=sa.create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE users (id TEXT PRIMARY KEY)"))
        conn.execute(sa.text("CREATE TABLE properties (id TEXT PRIMARY KEY, owner_id TEXT, plan_tier TEXT, plan_expires_at DATETIME)"))
        conn.execute(sa.text("CREATE TABLE payments (id TEXT PRIMARY KEY, property_id TEXT)"))
        conn.execute(sa.text("INSERT INTO users VALUES ('owner-original')"))
        conn.execute(sa.text("INSERT INTO properties VALUES ('free','owner-original','Free',NULL),('boost','owner-original','Boost','2099-01-01 00:00:00')"))
        conn.execute(sa.text("INSERT INTO payments VALUES ('payment-original','boost')"))
        migration.op=Operations(MigrationContext.configure(conn));migration.upgrade()
        assert conn.execute(sa.text("SELECT id, is_active FROM users")).one()==("owner-original",1)
        props=conn.execute(sa.text("SELECT id, plan_expires_at, availability_confirmed_at, availability_expires_at FROM properties ORDER BY id")).all()
        assert len(props)==2 and props[0][1]=="2099-01-01 00:00:00"
        assert all(row[2] is None and row[3] for row in props)
        assert conn.execute(sa.text("SELECT * FROM payments")).one()==("payment-original","boost")
        with pytest.raises(RuntimeError,match="Refusing"):
            migration.downgrade()
    engine.dispose()

@pytest.mark.asyncio
async def test_paid_media_limits_and_expired_entitlements(client,db_session):
    owner, _ = await signup(client,"9000044406","landlord")
    created=(await client.post("/api/v1/properties",headers=owner,json=listing())).json()
    path="/api/v1/properties/"+created["id"]
    prop=await db_session.get(Property,uuid.UUID(created["id"]))
    for tier,limit in ((PlanTier.BOOST,12),(PlanTier.ASSISTED,20)):
        prop.plan_tier=tier
        prop.plan_expires_at=datetime.now(timezone.utc)+timedelta(days=2)
        await db_session.commit()
        assert (await client.patch(path,headers=owner,json={"images":["/a.jpg"]*(limit+1)})).status_code==422
        assert (await client.patch(path,headers=owner,json={"images":["/a.jpg"]*limit,"video_url":"/tour.mp4"})).status_code==200
    prop.plan_expires_at=datetime.now(timezone.utc)-timedelta(seconds=1)
    await db_session.commit()
    assert (await client.get(path)).status_code==404
    assert (await client.post(path+"/confirm-availability",headers=owner)).status_code==409
    assert (await client.post(path+"/confirm-availability?renew_free=true",headers=owner)).status_code==422
    assert (await client.patch(path,headers=owner,json={"images":["/a.jpg"]*5,"video_url":None})).status_code==200
    renewed=await client.post(path+"/confirm-availability?renew_free=true",headers=owner)
    assert renewed.status_code==200 and renewed.json()["plan_tier"]=="Free"
    assert (await client.get(path)).json()["plan_tier"]=="Free"
