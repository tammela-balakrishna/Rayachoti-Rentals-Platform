"""Regression budgets for the public listing hot path, using a disposable database."""
from datetime import datetime, timedelta, timezone
from sqlalchemy import event
import pytest

from app.models.property import BHKType, Property
from app.models.user import User, UserRole
from app.services.property_service import search_properties


@pytest.mark.asyncio
async def test_public_search_query_budget_and_freshness(db_session):
    owner = User(name="Test owner", phone="+919876543210", email="owner@example.test",
                 role=UserRole.LANDLORD, password_hash="private-test-hash")
    suspended = User(name="Suspended", phone="+919876543211",
                     role=UserRole.LANDLORD, password_hash="test", is_active=False)
    db_session.add_all([owner, suspended])
    await db_session.flush()
    now = datetime.now(timezone.utc)

    def listing(slug, owner_id, **overrides):
        return Property(**{
            "slug": slug, "title": slug, "owner_id": owner_id,
            "rent_amount": 5000, "security_deposit": 10000,
            "bhk_type": BHKType("2BHK"), "neighborhood": "Masapeta",
            "full_address": "private address", "is_active": True,
            "availability_confirmed_at": now,
            "availability_expires_at": now + timedelta(days=2),
            "plan_expires_at": now + timedelta(days=30),
            **overrides,
        })

    db_session.add_all([
        listing("verified", owner.id, is_verified=True),
        listing("direct", owner.id),
        listing("outdated", owner.id, availability_expires_at=now-timedelta(days=1)),
        listing("rented", owner.id, rental_status="rented"),
        listing("suspended", suspended.id, is_verified=True),
    ])
    await db_session.commit()
    db_session.expunge_all()  # Exercise actual eager loading, not identity-map hits.
    statements = []
    engine = db_session.bind.sync_engine

    def record(conn, cursor, statement, parameters, context, executemany):
        statements.append(statement)

    event.listen(engine, "before_cursor_execute", record)
    try:
        data = await search_properties(db_session, neighborhoods=["Masapeta"], page_size=1)
        assert (data.total, data.verified_total, data.total_pages) == (2, 1, 2)
        assert data.items[0].slug == "verified"
        assert data.items[0].owner.name == "Test owner"
        assert len(statements) == 2, statements
        assert "password_hash" not in statements[-1]
        assert "users_1.email" not in statements[-1]
        assert "private address" not in data.model_dump_json()
        statements.clear()
        second = await search_properties(db_session, neighborhoods=["Masapeta"], page=2, page_size=1)
        assert second.items[0].slug == "direct"
        assert len(statements) == 2
        statements.clear()
        empty = await search_properties(db_session, verified_only=True, page=2, page_size=1)
        assert empty.total == empty.verified_total == 1 and empty.items == []
        assert len(statements) == 1
        statements.clear()
        no_match = await search_properties(db_session, neighborhoods=["Unknown"])
        assert no_match.total == no_match.verified_total == 0 and no_match.items == []
        assert len(statements) == 1
    finally:
        event.remove(engine, "before_cursor_execute", record)
