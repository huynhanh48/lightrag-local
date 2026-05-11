"""SQLAlchemy 2.0 async engine, session factory, declarative Base.

Lazy initialisation: the engine is built on first call to `get_engine()` so
that importing this module does not open a TCP connection at app boot.
"""

from __future__ import annotations

from collections.abc import AsyncGenerator
from functools import lru_cache

from sqlalchemy.ext.asyncio import (
    AsyncAttrs,
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.orm import DeclarativeBase

from app.core.config import Settings, get_settings


def _build_dsn(settings: Settings) -> str:
    return (
        f"postgresql+asyncpg://{settings.pg_user}:{settings.pg_password}"
        f"@{settings.pg_host}:{settings.pg_port}/{settings.pg_database}"
    )


@lru_cache(maxsize=1)
def get_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(
        _build_dsn(settings),
        pool_size=settings.pg_max_connections,
        pool_pre_ping=True,
        future=True,
    )


@lru_cache(maxsize=1)
def get_session_factory() -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(get_engine(), expire_on_commit=False)


class Base(AsyncAttrs, DeclarativeBase):
    """Declarative base for every ORM model."""


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency: yields a request-scoped AsyncSession."""
    async with get_session_factory()() as session:
        yield session


# Register every ORM model so `Base.metadata` knows them at migration time.
import app.models.api_key  # noqa: F401, E402
import app.models.document  # noqa: F401, E402
import app.models.workspace  # noqa: F401, E402
