"""Signature rental lifecycle tests. All accounts and storage are isolated."""
from datetime import datetime, timedelta, timezone
import uuid
import importlib.util
from pathlib import Path

import pytest
from sqlalchemy import select, func
from app.models.property import Property
from app.models.notification import Notification
from app.services.property_lifecycle import availability_reminders
from app.services.property_service import local_date
from tests.test_listing_lifecycle import signup, listing

ROOT = "/api/v1/properties"


@pytest.mark.asyncio
async def test_upcoming_radar_and_interest_lifecycle(client, db_session):
    owner, oid = await signup(client, "9000060101", "landlord")
    other, _ = await signup(client, "9000060102", "landlord")
    tenant, tid = await signup(client, "9000060103", "tenant")
    tenant2, tid2 = await signup(client, "9000060104", "tenant")
    now = datetime.now(timezone.utc)
    date = (local_date(now) + timedelta(days=8)).isoformat()
    assert (await client.put("/api/v1/notifications/preferences", headers=tenant,
        json={"enabled":True})).status_code == 200
    created = await client.post(ROOT, headers=owner, json=listing(available_from=date))
    assert created.status_code == 201, created.text
    p = created.json(); pid = p["id"]; path = ROOT + "/" + pid
    assert p["availability_state"] == "upcoming"
    assert (await client.get(ROOT)).json()["total"] == 0
    assert (await client.get(ROOT, params={"upcoming_days":7})).json()["total"] == 0
    assert (await client.get(ROOT, params={"upcoming_days":15})).json()["items"][0]["id"] == pid
    assert (await client.get(ROOT, params={"upcoming_days":14})).status_code == 422
    visible = (await client.get(path)).json()
    assert visible["availability_state"] == "upcoming"
    assert "full_address" not in visible and "latitude" not in visible
    map_path = "/api/v1/discovery/nearby"
    params = {"lat":14.05,"lon":78.75,"radius_km":2}
    assert (await client.get(map_path, params=params)).json()["items"] == []
    mapped = (await client.get(map_path, params={**params,"upcoming_days":15,"neighborhood":"Masapeta"})).json()["items"]
    assert len(mapped) == 1 and mapped[0]["available_from"] == date
    assert (await client.get(map_path, params={**params,"upcoming_days":15,"neighborhood":"S.N. Colony"})).json()["items"] == []
    assert (await client.put(path+"/interest",headers=owner)).status_code == 403
    assert (await client.put(path+"/interest")).status_code == 401
    for _ in range(2):
        assert (await client.put(path+"/interest",headers=tenant)).json() == {"subscribed":True}
    assert (await client.get(path+"/interest",headers=tenant2)).json() == {"subscribed":False}
    assert (await client.put(path+"/interest",headers=tenant2)).status_code == 200
    prop = await db_session.get(Property,uuid.UUID(pid))
    prop.available_from = local_date(now)-timedelta(days=1)
    await db_session.commit()
    assert (await client.get(ROOT, params={"upcoming_days":30})).json()["total"] == 0
    assert (await client.get(ROOT)).json()["total"] == 0
    assert (await client.get(path)).status_code == 404
    assert (await client.get(ROOT+"/me/interests",headers=tenant2)).json() == [{"id":pid,"title":None}]
    assert (await client.delete(path+"/interest",headers=tenant2)).json() == {"subscribed":False}
    assert (await client.post(path+"/confirm-availability",headers=owner)).status_code == 409
    assert (await client.patch(path+"/rental-availability",headers=other,json={"status":"available"})).status_code == 403
    assert (await client.patch(path+"/rental-availability",headers=owner,json={"status":"available"})).json()["id"] == pid
    assert (await client.get(ROOT,params={"sort_by":"confirmed_recently"})).json()["items"][0]["availability_state"] == "available_now"
    assert (await client.post(path+"/confirm-availability",headers=owner)).status_code == 200
    assert (await db_session.scalar(select(func.count(Notification.id)).where(Notification.user_id==uuid.UUID(tid), Notification.kind.in_(["property_available","new_listing"])))) == 1
    assert (await db_session.scalar(select(func.count(Notification.id)).where(Notification.user_id==uuid.UUID(tid2)))) == 0
    assert (await client.patch(path,headers=owner,json={"rent_amount":5500})).status_code == 200
    assert (await client.patch(path+"/rental-availability",headers=owner,json={"status":"rented"})).status_code == 200
    assert (await client.get(ROOT)).json()["total"] == 0
    assert (await client.patch(path+"/rental-availability",headers=owner,json={"status":"available"})).status_code == 200
    assert (await db_session.scalar(select(func.count(Notification.id)).where(Notification.user_id==uuid.UUID(tid), Notification.kind=="property_available"))) == 2
    assert (await client.get(path+"/history",headers=tenant)).status_code == 403
    assert (await client.get(path+"/history",headers=other)).status_code == 404
    history = await client.get(path+"/history",headers=owner)
    assert history.status_code == 200
    assert "no-store" in history.headers["cache-control"] and "actor_id" not in history.text
    events = history.json()["items"]
    assert {e["event_type"] for e in events} >= {"created","rent_changed","availability_changed","availability_confirmed"}
    assert {e["rent_amount"] for e in events} == {5000,5500}
    assert (await client.get(path+"/history",headers=owner,params={"limit":1})).json()["has_more"] is True


@pytest.mark.asyncio
async def test_stale_confirmation_and_reminder_dedup(client, db_session):
    owner, oid = await signup(client,"9000060201","landlord")
    created = (await client.post(ROOT,headers=owner,json=listing())).json()
    prop = await db_session.get(Property,uuid.UUID(created["id"]))
    now = datetime.now(timezone.utc)
    prop.availability_expires_at = now-timedelta(days=1)
    await db_session.commit()
    assert (await client.get(ROOT)).json()["total"] == 0
    assert await availability_reminders(db_session,now) == 1
    await db_session.commit()
    assert await availability_reminders(db_session,now) == 0
    assert (await db_session.scalar(select(func.count(Notification.id)).where(Notification.user_id==uuid.UUID(oid),Notification.kind=="availability_reminder"))) == 1
    prop.availability_expires_at = now + timedelta(hours=1)
    await db_session.commit()
    assert await availability_reminders(db_session,now+timedelta(days=1)) == 1


def test_signature_migration_preserves_existing_records():
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path=Path(__file__).resolve().parents[1]/"alembic/versions/20261220_0012_property_lifecycle.py"
    spec=importlib.util.spec_from_file_location("signature_migration",path)
    migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    engine=sa.create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE users (id TEXT PRIMARY KEY)"))
        conn.execute(sa.text("CREATE TABLE properties (id TEXT PRIMARY KEY, owner_id TEXT, rental_status TEXT, available_from DATE, is_active BOOLEAN, availability_expires_at DATETIME, availability_confirmed_at DATETIME)"))
        conn.execute(sa.text("CREATE TABLE payments (id TEXT PRIMARY KEY, property_id TEXT)"))
        conn.execute(sa.text("INSERT INTO users VALUES ('original-owner')"))
        conn.execute(sa.text("INSERT INTO properties VALUES ('original-property','original-owner','available','2020-01-01',true,NULL,NULL)"))
        conn.execute(sa.text("INSERT INTO payments VALUES ('original-payment','original-property')"))
        migration.op=Operations(MigrationContext.configure(conn));migration.upgrade()
        assert conn.execute(sa.text("SELECT id,owner_id,available_from,availability_upcoming,availability_confirmed_at FROM properties")).one()==("original-property","original-owner","2020-01-01",1,None)
        assert conn.execute(sa.text("SELECT * FROM payments")).one()==("original-payment","original-property")
        assert conn.execute(sa.text("SELECT count(*) FROM property_lifecycle_events")).scalar()==0
        with pytest.raises(RuntimeError):
            migration.downgrade()
    engine.dispose()


@pytest.mark.asyncio
async def test_upcoming_reminder_not_suppressed_by_earlier_confirmation(client,db_session):
    owner,oid=await signup(client,"9000060202","landlord")
    now=datetime.now(timezone.utc)
    expected=local_date(now)+timedelta(days=10)
    created=await client.post(ROOT,headers=owner,json=listing(available_from=expected.isoformat()))
    assert created.status_code==201,created.text
    prop=await db_session.get(Property,uuid.UUID(created.json()["id"]))
    prop.availability_expires_at=now+timedelta(hours=1)
    await db_session.commit()
    assert await availability_reminders(db_session,now+timedelta(hours=2))==1
    await db_session.commit()
    due=now+timedelta(days=10)
    assert await availability_reminders(db_session,due)==1
    await db_session.commit()
    assert await availability_reminders(db_session,due)==0
    keys=(await db_session.scalars(select(Notification.event_key).where(Notification.user_id==uuid.UUID(oid)))).all()
    assert any(k.startswith("availability:") for k in keys)
    assert any(k.startswith("upcoming-due:") for k in keys)
    assert (await client.get(ROOT)).json()["total"]==0
