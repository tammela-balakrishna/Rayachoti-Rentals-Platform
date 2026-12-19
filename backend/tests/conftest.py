"""Pytest fixtures providing isolated async in-memory DB and FastAPI test client."""

from collections.abc import AsyncGenerator
import os

# Configure test environment before importing app settings/database
os.environ.update({
    "ENVIRONMENT": "development",
    "DEBUG": "true",
    "ALLOW_MOCK_PAYMENTS": "true",
    "GEMINI_API_KEY": "",
    "GEOAPIFY_API_KEY": "",
    "FCM_ENABLED": "false",
    "FIREBASE_SERVICE_ACCOUNT_JSON": "",
    "GOOGLE_APPLICATION_CREDENTIALS": "",
    "RAZORPAY_KEY_ID": "",
    "RAZORPAY_KEY_SECRET": "",
    "RAZORPAY_WEBHOOK_SECRET": "test_webhook_secret_123",
    "JWT_SECRET_KEY": "test-jwt-secret-key-at-least-32-characters-long",
    "DATABASE_URL": "sqlite+aiosqlite:///:memory:",
    "DB_SSL_REQUIRE": "false",
    "ALLOW_LEGACY_AUTH": "true",
    "SUPABASE_URL": "",
    "SUPABASE_PUBLISHABLE_KEY": "",
})

from httpx import ASGITransport, AsyncClient
import pytest
import pytest_asyncio
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.database import get_db
from app.main import app
from app.models import Base

TEST_DB_URL = "sqlite+aiosqlite:///:memory:"


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create fresh schema per test using async SQLite."""
    engine = create_async_engine(TEST_DB_URL, echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(
        bind=engine,
        class_=AsyncSession,
        expire_on_commit=False,
        autoflush=False,
    )
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    """FastAPI AsyncClient with overridden get_db dependency."""

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = override_get_db
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()
