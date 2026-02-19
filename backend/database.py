"""
Database Connection — HealthBridge
Uses aiosqlite for local SQLite (no PostgreSQL install needed for hackathon)
Switch DATABASE_URL to PostgreSQL for production.
"""

import os
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase

# ── Config ───────────────────────────────────────────────────────────────────
# Default: SQLite (zero-config, works instantly locally)
# For PostgreSQL: set env var DATABASE_URL=postgresql+asyncpg://user:pass@localhost/healthbridge
DATABASE_URL = os.getenv(
    "DATABASE_URL",
    "sqlite+aiosqlite:///./healthbridge.db"   # created automatically in backend/
)

engine = create_async_engine(
    DATABASE_URL,
    echo=False,       # set True to see SQL queries during dev
    future=True,
)

AsyncSessionLocal = sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


class Base(DeclarativeBase):
    pass


async def create_tables():
    """Create all tables on startup (idempotent)."""
    # Import models so Base knows about them
    import models  # noqa: F401
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)


async def get_db():
    """Dependency: yields a DB session per request."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()
