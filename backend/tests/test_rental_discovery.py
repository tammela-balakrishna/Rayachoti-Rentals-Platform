"""Rental discovery regression tests. All users/data are isolated SQLite fixtures."""
import uuid

import pytest
from sqlalchemy import select

from app.models.property import Property
from tests.test_listing_lifecycle import signup


async def create_listing(client, phone, **overrides):
    headers, _ = await signup(client, phone, "landlord")
    listing = dict(title="Spacious rental near Community Park", rent_amount=5000,
                   security_deposit=10000, bhk_type="2BHK", neighborhood="Masapeta",
                   landmark="Community Park", full_address="Private secret door 77",
                   furnishing="Fully Furnished", amenities={"water_24x7": True, "car_parking": True})
    listing.update(overrides)
    response = await client.post("/api/v1/properties", headers=headers, json=listing)
    assert response.status_code == 201, response.text
    return response.json(), headers


@pytest.mark.asyncio
async def test_expanded_types_create_update_and_discover(client):
    types = ["Single Room", "Studio / 1RK", "PG / Hostel", "Office", "Godown"]
    for index, kind in enumerate(types):
        created, headers = await create_listing(client, f"900007770{index}", bhk_type=kind)
        result = await client.get("/api/v1/properties", params={"bhk_type": kind})
        assert result.status_code == 200
        assert [x["id"] for x in result.json()["items"]] == [created["id"]]
        changed = await client.patch("/api/v1/properties/" + created["id"], headers=headers, json={"bhk_type": "Shop"})
        assert changed.status_code == 200 and changed.json()["bhk_type"] == "Shop"
    assert (await client.get("/api/v1/properties", params={"bhk_type": "Shop"})).json()["total"] == len(types)
    assert (await client.get("/api/v1/properties", params={"bhk_type": "garbage"})).status_code == 422


@pytest.mark.asyncio
async def test_advanced_search_filters_and_sort(client, db_session):
    first, _ = await create_listing(client,"9000077710",title="Family home near park",rent_amount=5000,security_deposit=10000)
    second, _ = await create_listing(client,"9000077711",title="Small studio near park",rent_amount=3000,security_deposit=1000,bhk_type="Studio / 1RK",amenities={"water_24x7":True,"car_parking":False})
    third, _ = await create_listing(client,"9000077712",title="Office near Market",rent_amount=8000,security_deposit=500,bhk_type="Office",neighborhood="Kothapeta",
                                   furnishing="Unfurnished",amenities={"water_24x7":True,"car_parking":True})
    path="/api/v1/properties"
    async def search(**params):
        response=await client.get(path,params=params)
        assert response.status_code==200,response.text
        return response.json()

    assert [x["id"] for x in (await search(min_rent=4000,max_rent=6000,furnishing="Fully Furnished",amenity="water_24x7,car_parking"))["items"]]==[first["id"]]
    assert {x["id"] for x in (await search(max_move_in=9000))["items"]} == {second["id"],third["id"]}
    assert [x["id"] for x in (await search(sort_by="move_in_asc"))["items"]]==[second["id"],third["id"],first["id"]]
    assert [x["id"] for x in (await search(q="2BHK Park"))["items"]]==[first["id"]]
    assert (await search(q="Secret door"))["total"] == 0
    assert (await search(q="%"))["total"] == 0
    assert (await search(neighborhood="మాసాపేట"))["total"] == 2
    assert (await search(q="మాసాపేట"))["total"] == 2
    assert (await search(neighborhood="Kothapeta / Kothapalli"))["total"] == 1
    assert (await search(q="కొత్తపేట"))["total"] == 1
    assert (await search(neighborhood="masapeta",sort_by="move_in_asc",page=2,page_size=1))["items"][0]["id"]==first["id"]
    row=await db_session.get(Property,uuid.UUID(first["id"]))
    row.is_verified=True
    await db_session.commit()
    result=await search(amenity="car_parking")
    assert (result["total"],result["verified_total"])==(2,1)
    assert (await client.get(path,params={"amenity":"unknown"})).status_code==422
    assert (await client.get(path,params={"min_rent":10000,"max_rent":1000})).status_code==422
    assert (await client.get(path,params={"max_move_in":-1})).status_code==422


def test_postgres_enum_migration_emits_only_additive_ddl():
    import importlib.util
    from pathlib import Path
    from io import StringIO
    from alembic.migration import MigrationContext
    from alembic.operations import Operations
    path=Path(__file__).resolve().parents[1]/"alembic/versions/20261219_0007_rental_types.py"
    spec=importlib.util.spec_from_file_location("rentaltype_migration",path)
    migration=importlib.util.module_from_spec(spec); spec.loader.exec_module(migration)
    buffer=StringIO()
    migration.op=Operations(MigrationContext.configure(dialect_name="postgresql",opts={"as_sql":True,"output_buffer":buffer}))
    migration.upgrade()
    statements=buffer.getvalue()
    assert statements.count("ALTER TYPE bhk_type_enum ADD VALUE IF NOT EXISTS") == 5
    assert "DROP" not in statements and "DELETE" not in statements and "UPDATE" not in statements
    with pytest.raises(RuntimeError):
        migration.downgrade()
