"""Synthetic PostgreSQL profile. Refuses any database except the local empty CI DB."""
import asyncio
import os
import statistics
from datetime import timedelta
from time import perf_counter

from sqlalchemy import insert, text
from sqlalchemy.engine import make_url

URL = make_url(os.environ["DATABASE_URL"])
if (URL.drivername != "postgresql+asyncpg" or URL.host != "127.0.0.1"
        or URL.database != "rr_benchmark" or URL.username != "rr_benchmark"):
    raise SystemExit("Use only the disposable loopback rr_benchmark database.")
os.environ.update(ENVIRONMENT="development", DB_SSL_REQUIRE="false",
                  GEMINI_API_KEY="", FCM_ENABLED="false", DB_POOL_SIZE="5", DB_MAX_OVERFLOW="5")

from app.database import engine, AsyncSessionLocal
from app.models import Base
from app.models.base import utc_now
from app.models.property import Property, BHKType
from app.models.user import User, UserRole
from app.services.property_service import search_properties

INDEX = "ix_properties_neighborhood_lower"


async def main():
    try:
        async with engine.begin() as conn:
            existing = (await conn.execute(text("SELECT count(*) FROM information_schema.tables WHERE table_schema = 'public'"))).scalar_one()
            if existing:
                raise RuntimeError("Benchmark requires an empty database.")
            await conn.run_sync(Base.metadata.create_all)
            await conn.execute(text(f"DROP INDEX {INDEX}"))
        now = utc_now()
        async with AsyncSessionLocal() as db:
            owner = User(name="Synthetic owner", phone="+919876543210", role=UserRole.LANDLORD, password_hash="not-a-real-password")
            db.add(owner)
            await db.flush()
            for start in range(0,10000,500):
                await db.execute(insert(Property), [
                    dict(owner_id=owner.id, slug=f"synthetic-{i}", title=f"Synthetic listing {i}",
                         neighborhood="Masapeta" if i % 100 == 0 else "Kothapeta",
                         rent_amount=5000+i%2000, security_deposit=10000, bhk_type=BHKType.TWO_BHK,
                         full_address="synthetic", availability_expires_at=now+timedelta(days=2),
                         availability_confirmed_at=now, plan_expires_at=now+timedelta(days=30))
                    for i in range(start,start+500)
                ])
            await db.commit()

        async def profile(label):
            async with engine.begin() as conn:
                await conn.execute(text("ANALYZE properties"))
                plan = (await conn.execute(text("EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) SELECT id FROM properties WHERE lower(neighborhood) = 'masapeta'"))).scalar_one()
                print(label, "query plan:", plan)
            gate = asyncio.Semaphore(10)
            async def one():
                async with gate, AsyncSessionLocal() as db:
                    start = perf_counter()
                    result = await search_properties(db, neighborhoods=["Masapeta"])
                    assert result.total == 100 and len(result.items) == 12
                    return (perf_counter()-start)*1000, [item.id for item in result.items]
            results = await asyncio.gather(*(one() for _ in range(100)))
            timings = sorted(t for t,_ in results)
            assert all(ids == results[0][1] for _,ids in results)
            print(label, "requests=100 concurrency=10 p50_ms=", round(statistics.median(timings),2),
                  "p95_ms=", round(timings[94],2))
            return results[0][1]

        before = await profile("before")
        async with engine.begin() as conn:
            await conn.execute(text(f"CREATE INDEX {INDEX} ON properties (lower(neighborhood))"))
        assert before == await profile("after")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(main())
