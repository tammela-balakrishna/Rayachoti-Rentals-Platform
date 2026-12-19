"""Isolated request and owner response authorization / lifecycle regression tests."""
from datetime import timedelta
import uuid

import pytest
from sqlalchemy import func, select

from app.models.base import utc_now
from app.models.rental_requirement import RentalRequirement, RentalRequirementOffer
from app.models.property import Property
from app.models.user import User
from tests.test_listing_lifecycle import signup, listing

ROOT = "/api/v1/rental-requirements"
PAYLOAD = {"bhk_type": "1BHK", "neighborhood_slug": "masapeta", "max_rent": 6000, "share_with_owners": True}


@pytest.mark.asyncio
async def test_private_requests_owner_offers_and_lifecycle(client, db_session):
    tenant, tid = await signup(client, "9000099101", "tenant")
    other, _ = await signup(client, "9000099102", "tenant")
    owner, oid = await signup(client, "9000099103", "landlord")
    other_owner, _ = await signup(client, "9000099104", "landlord")
    assert (await client.get(ROOT + "/open")).status_code == 401
    assert (await client.get(ROOT + "/open", headers=tenant)).status_code == 403
    assert (await client.get(ROOT + "/mine", headers=owner)).status_code == 403
    assert (await client.post(ROOT, headers=owner, json=PAYLOAD)).status_code == 403
    for changes in ({"share_with_owners":False}, {"max_rent":0}, {"max_rent":1.5},
                    {"neighborhood_slug":"outside-town"}, {"move_in_date":"2000-01-01"},
                    {"tenant_id":tid}, {"bhk_type":"invalid"}):
        assert (await client.post(ROOT, headers=tenant, json=PAYLOAD | changes)).status_code == 422
    response = await client.post(ROOT, headers=tenant, json=PAYLOAD)
    assert response.status_code == 201, response.text
    req = response.json()
    rid = req["id"]
    path = ROOT + "/" + rid
    assert req["status"] == "open"
    assert (await client.get(ROOT + "/mine", headers=other)).json()["items"] == []
    opened = (await client.get(ROOT + "/open", headers=owner)).json()["items"][0]
    assert set(opened) == {"id", "bhk_type", "neighborhood_slug", "max_rent", "move_in_date", "created_at", "expires_at", "status"}
    for method, suffix in (("get","/offers"),("post","/close")):
        assert (await getattr(client,method)(path+suffix,headers=other)).status_code == 404
    first = await client.post("/api/v1/properties", headers=owner, json=listing())
    assert first.status_code == 201, first.text
    prop_id = first.json()["id"]
    second = await client.post("/api/v1/properties", headers=other_owner, json=listing())
    assert second.status_code == 201
    other_id = second.json()["id"]
    assert (await client.post(path+"/offers",headers=owner,json={"property_id":other_id})).status_code == 404
    assert (await client.post(path+"/offers",headers=tenant,json={"property_id":prop_id})).status_code == 403
    assert (await client.get(path+"/offers",headers=owner)).status_code == 403
    prop = await db_session.get(Property, uuid.UUID(prop_id))
    # Real availability, rent, and location are checked every time.
    prop.rent_amount = 9000; await db_session.commit()
    assert (await client.get(path+"/eligible-properties",headers=owner)).json() == []
    assert (await client.post(path+"/offers",headers=owner,json={"property_id":prop_id})).status_code == 404
    prop.rent_amount = 5000; prop.neighborhood = "Kothapeta"; await db_session.commit()
    assert (await client.get(path+"/eligible-properties",headers=owner)).json() == []
    prop.neighborhood = "మాసాపేట"; await db_session.commit()
    eligible = (await client.get(path+"/eligible-properties",headers=owner)).json()
    assert len(eligible) == 1 and eligible[0]["property_id"] == prop_id and not eligible[0]["already_offered"]
    assert "full_address" not in eligible[0] and "owner_id" not in eligible[0]
    for _ in range(2):
        assert (await client.post(path+"/offers",headers=owner,json={"property_id":prop_id})).json()["already_offered"] is True
    assert (await db_session.execute(select(func.count(Offer.id)))).scalar_one() == 1
    assert (await client.get(path+"/offers",headers=tenant)).json()[0]["property_id"] == prop_id
    prop.availability_expires_at = utc_now()-timedelta(seconds=1)
    await db_session.commit()
    assert (await client.get(path+"/offers",headers=tenant)).json() == []
    assert (await client.post(path+"/offers",headers=owner,json={"property_id":prop_id})).status_code == 404
    prop.availability_expires_at = utc_now()+timedelta(days=1)
    await db_session.commit()
    owner_model = await db_session.get(User, uuid.UUID(oid))
    owner_model.is_active = False; await db_session.commit()
    assert (await client.get(path+"/offers",headers=tenant)).json() == []
    assert (await client.get(ROOT+"/open",headers=owner)).status_code == 403
    owner_model.is_active = True; await db_session.commit()
    assert (await client.post(path+"/close",headers=tenant)).json()["status"] == "closed"
    assert (await client.post(path+"/close",headers=tenant)).json()["status"] == "closed"
    assert (await client.get(ROOT+"/open",headers=owner)).json()["items"] == []
    assert (await client.post(path+"/offers",headers=owner,json={"property_id":prop_id})).status_code == 404
    assert (await client.get(path+"/offers",headers=tenant)).json()[0]["property_id"] == prop_id


Offer = RentalRequirementOffer


@pytest.mark.asyncio
async def test_request_quota_expiry_and_suspended_tenant(client, db_session):
    tenant, tid = await signup(client, "9000099201", "tenant")
    owner, _ = await signup(client, "9000099202", "landlord")
    ids = []
    for _ in range(5):
        response = await client.post(ROOT, headers=tenant, json=PAYLOAD)
        assert response.status_code == 201
        ids.append(response.json()["id"])
    assert (await client.post(ROOT, headers=tenant, json=PAYLOAD)).status_code == 409
    req = await db_session.get(RentalRequirement, uuid.UUID(ids[0]))
    req.expires_at = utc_now()-timedelta(seconds=1); await db_session.commit()
    assert (await client.get(ROOT+"/"+ids[0]+"/eligible-properties",headers=owner)).status_code == 404
    history = (await client.get(ROOT+"/mine",headers=tenant)).json()["items"]
    assert next(r for r in history if r["id"]==ids[0])["status"] == "expired"
    assert (await client.post(ROOT, headers=tenant, json=PAYLOAD)).status_code == 201
    user = await db_session.get(User, uuid.UUID(tid))
    user.is_active = False; await db_session.commit()
    assert (await client.get(ROOT+"/open",headers=owner)).json()["items"] == []
    assert (await client.get(ROOT+"/mine",headers=tenant)).status_code == 403


def test_additive_migration_preserves_existing_rows():
    import importlib.util
    from pathlib import Path
    import sqlalchemy as sa
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path = Path(__file__).resolve().parents[1]/"alembic/versions/20261219_0008_rental_requirements.py"
    spec = importlib.util.spec_from_file_location("rental_migration", path)
    migration = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(migration)
    engine = sa.create_engine("sqlite:///:memory:")
    with engine.begin() as conn:
        conn.execute(sa.text("CREATE TABLE users (id TEXT PRIMARY KEY)"))
        conn.execute(sa.text("CREATE TABLE properties (id TEXT PRIMARY KEY)"))
        conn.execute(sa.text("INSERT INTO users VALUES ('existing-user')"))
        conn.execute(sa.text("INSERT INTO properties VALUES ('existing-property')"))
        with Operations.context(MigrationContext.configure(conn)):
            migration.upgrade()
        assert conn.scalar(sa.text("SELECT id FROM users")) == "existing-user"
        assert conn.scalar(sa.text("SELECT id FROM properties")) == "existing-property"
        assert {"rental_requirements", "rental_requirement_offers"}.issubset(sa.inspect(conn).get_table_names())
