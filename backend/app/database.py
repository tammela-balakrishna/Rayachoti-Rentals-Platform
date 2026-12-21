"""Async SQLAlchemy 2.0 engine, session management, and Amazon RDS SSL setup."""

from collections.abc import AsyncGenerator
import ssl
import os

from sqlalchemy import text
from sqlalchemy.pool import NullPool
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.config import settings


def _build_connect_args(database_url: str) -> dict:
    """Configure driver-specific connection args (e.g., SSL for Amazon RDS)."""
    if not database_url.startswith("postgresql+asyncpg"):
        return {}
    args = {"timeout": settings.DB_CONNECT_TIMEOUT}
    if settings.DB_SSL_REQUIRE:
        args["ssl"] = ssl.create_default_context()
    return args


def create_engine_for_url(database_url: str) -> AsyncEngine:
    """Create an async SQLAlchemy engine tuned for Postgres/RDS or SQLite."""
    kwargs: dict = {
        "echo": settings.DB_ECHO,
        "connect_args": _build_connect_args(database_url),
    }
    if not database_url.startswith("sqlite") and os.getenv("AWS_LAMBDA_FUNCTION_NAME"):
        kwargs["poolclass"] = NullPool
    elif not database_url.startswith("sqlite"):
        kwargs.update(
            {
                "pool_pre_ping": True,
                "pool_size": settings.DB_POOL_SIZE,
                "max_overflow": settings.DB_MAX_OVERFLOW,
            }
        )
    return create_async_engine(database_url, **kwargs)


engine: AsyncEngine = create_engine_for_url(settings.DATABASE_URL)

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autoflush=False,
)


class Base(DeclarativeBase):
    """Base declarative class shared across all SQLAlchemy ORM models."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session and roll back automatically on error."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        except Exception:
            await session.rollback()
            raise


async def verify_db_connection() -> bool:
    """Run a lightweight connectivity check against the configured database."""
    async with engine.connect() as conn:
        await conn.execute(text("SELECT 1"))
    return True
