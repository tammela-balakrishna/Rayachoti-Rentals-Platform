"""Private saved properties, live public comparison, and migration regression tests."""
from datetime import timedelta
import uuid

import pytest
from sqlalchemy import func, select

from app.models.base import utc_now
from app.models.property import Property
from app.models.saved_property import SavedProperty
from app.models.user import User
from tests.test_listing_lifecycle import listing, signup

ROOT = "/api/v1/saved-properties"
COMPARE = "/api/v1/property-comparison"


async def create_listing(client, phone, **changes):
    owner, owner_id = await signup(client, phone, "landlord")
    result = await client.post("/api/v1/properties", headers=owner, json=listing() | changes)
    assert result.status_code == 201, result.text
    return result.json()["id"], owner_id


@pytest.mark.asyncio
async def test_shortlist_scoped_idempotent_and_unavailable(client, db_session):
    tenant, tenant_id = await signup(client, "9000099301", "tenant")
    other, _ = await signup(client, "9000099302", "tenant")
    landlord, _ = await signup(client, "9000099303", "landlord")
    pid, owner_id = await create_listing(client, "9000099304")
    path = ROOT + "/" + pid
    for method, route in [("get",ROOT),("get",ROOT+"/ids"),("put",path),("delete",path)]:
        assert (await getattr(client,method)(route)).status_code == 401
        assert (await getattr(client,method)(route,headers=landlord)).status_code == 403
    assert (await client.put(ROOT+"/"+str(uuid.uuid4()),headers=tenant)).status_code == 404
    for _ in range(2):
        response = await client.put(path,headers=tenant)
        assert response.status_code == 200 and response.json() == {"property_id":pid,"saved":True}
        assert "no-store" in response.headers["cache-control"]
    assert (await db_session.execute(select(func.count()).select_from(SavedProperty))).scalar_one() == 1
    assert (await client.get(ROOT+"/ids",headers=tenant)).json() == [pid]
    assert (await client.get(ROOT+"/ids",headers=other)).json() == []
    assert (await client.get(ROOT,headers=other)).json() == []
    assert (await client.delete(path,headers=other)).json()["saved"] is False
    result = await client.get(ROOT,headers=tenant)
    assert result.status_code == 200
    assert "no-store" in result.headers["cache-control"]
    prop = result.json()[0]["property"]
    assert prop["id"] == pid and prop["rent_amount"] == 5000
    assert not {"full_address","latitude","longitude","phone","email"}.intersection(prop)
    assert "phone" not in prop["owner"]
    model = await db_session.get(Property,uuid.UUID(pid))
    model.rent_amount = 6500; await db_session.commit()
    assert (await client.get(ROOT,headers=tenant)).json()[0]["property"]["rent_amount"] == 6500
    for hidden in ("inactive","plan","freshness","suspended"):
        owner_model = await db_session.get(User,uuid.UUID(owner_id))
        model.is_active = hidden != "inactive"
        model.plan_expires_at = utc_now() + timedelta(days=-1 if hidden == "plan" else 7)
        model.availability_expires_at = utc_now() + timedelta(days=-1 if hidden == "freshness" else 7)
        owner_model.is_active = hidden != "suspended"
        await db_session.commit()
        response = (await client.get(ROOT,headers=tenant)).json()[0]
        assert response["property_id"] == pid and response["property"] is None
        assert (await client.put(path,headers=other)).status_code == 404
        assert (await client.get(COMPARE,params={"property_id":pid})).json()[0]["property"] is None
    # Existing reference can still be removed safely even when the listing is hidden.
    for _ in range(2):
        assert (await client.delete(path,headers=tenant)).json() == {"property_id":pid,"saved":False}
    assert (await client.get(ROOT,headers=tenant)).json() == []
    assert await db_session.get(Property,uuid.UUID(pid)) is not None
    tenant_model = await db_session.get(User,uuid.UUID(tenant_id))
    tenant_model.is_active = False; await db_session.commit()
    assert (await client.get(ROOT,headers=tenant)).status_code == 403


@pytest.mark.asyncio
async def test_compare_guests_order_bounds_and_current_values(client, db_session):
    first, _ = await create_listing(client,"9000099401",rent_amount=4000,security_deposit=1000,amenities={"water_24x7":True})
    second, _ = await create_listing(client,"9000099402",rent_amount=6000,security_deposit=0,bhk_type="Shop")
    third, _ = await create_listing(client,"9000099403",rent_amount=7500,images=["https://example.test/a.jpg","https://example.test/b.jpg"])
    result = await client.get(COMPARE,params=[("property_id",pid) for pid in (third,first,second)])
    assert result.status_code == 200 and "no-store" in result.headers["cache-control"]
    entries = result.json()
    assert [e["property_id"] for e in entries] == [third,first,second]
    assert entries[0]["property"]["images"] == ["https://example.test/a.jpg"]
    assert entries[1]["property"]["rent_amount"] == 4000
    assert entries[1]["property"]["amenities"]["water_24x7"] is True
    assert entries[2]["property"]["bhk_type"] == "Shop"
    for e in entries:
        assert "full_address" not in e["property"] and "latitude" not in e["property"]
        assert e["property"]["view_count"] == 0
    for ids in ([],[first,first],[first,second,third,str(uuid.uuid4())],["invalid"]):
        assert (await client.get(COMPARE,params=[("property_id",pid) for pid in ids])).status_code == 422
    missing = str(uuid.uuid4())
    assert (await client.get(COMPARE,params={"property_id":missing})).json() == [{"property_id":missing,"property":None}]


@pytest.mark.asyncio
async def test_shortlist_quota(client, monkeypatch):
    import app.routers.saved_properties as router
    assert router.SAVED_LIMIT == 100
    monkeypatch.setattr(router,"SAVED_LIMIT",2)
    tenant, _ = await signup(client,"9000099501","tenant")
    ids = [(await create_listing(client,phone))[0] for phone in ("9000099502","9000099503","9000099504")]
    for pid in ids[:2]:
        assert (await client.put(ROOT+"/"+pid,headers=tenant)).status_code == 200
    assert (await client.put(ROOT+"/"+ids[0],headers=tenant)).status_code == 200
    assert (await client.put(ROOT+"/"+ids[2],headers=tenant)).status_code == 409
    assert (await client.delete(ROOT+"/"+ids[0],headers=tenant)).status_code == 200
    assert (await client.put(ROOT+"/"+ids[2],headers=tenant)).status_code == 200
    assert set((await client.get(ROOT+"/ids",headers=tenant)).json()) == set(ids[1:])


def test_saved_properties_migration_additive():
    import importlib.util
    from pathlib import Path
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path=Path(__file__).resolve().parents[1]/"alembic/versions/20261219_0009_saved_properties.py"
    spec=importlib.util.spec_from_file_location("saved_migration",path)
    migration=importlib.util.module_from_spec(spec);spec.loader.exec_module(migration)
    db=sa.create_engine("sqlite:///:memory:")
    with db.begin() as conn:
        conn.execute(sa.text("CREATE TABLE users (id TEXT PRIMARY KEY)"))
        conn.execute(sa.text("CREATE TABLE properties (id TEXT PRIMARY KEY)"))
        conn.execute(sa.text("INSERT INTO users VALUES ('existing-user')"))
        conn.execute(sa.text("INSERT INTO properties VALUES ('existing-property')"))
        with Operations.context(MigrationContext.configure(conn)):
            migration.upgrade()
        assert conn.scalar(sa.text("SELECT id FROM users"))=="existing-user"
        assert conn.scalar(sa.text("SELECT id FROM properties"))=="existing-property"
        assert set(sa.inspect(conn).get_pk_constraint("saved_properties")["constrained_columns"])=={"tenant_id","property_id"}
