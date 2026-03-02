"""
Database connection and session management.

Uses SQLAlchemy async with asyncpg for PostgreSQL.
"""

import ssl
from contextlib import asynccontextmanager
from typing import AsyncGenerator
from urllib.parse import urlparse, parse_qs, urlencode, urlunparse

from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import declarative_base


def _prepare_database_url(url: str) -> tuple[str, dict]:
    """
    Prepare DATABASE_URL for asyncpg.

    - Converts postgres:// to postgresql+asyncpg://
    - Extracts sslmode and converts to asyncpg ssl parameter

    Returns:
        Tuple of (cleaned_url, connect_args)
    """
    if not url:
        return url, {}

    # Convert postgres:// to postgresql+asyncpg://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql+asyncpg://", 1)

    # Parse URL to extract query params
    parsed = urlparse(url)
    query_params = parse_qs(parsed.query)

    connect_args = {}

    # Check for sslmode and convert to asyncpg ssl parameter
    if "sslmode" in query_params:
        sslmode = query_params.pop("sslmode")[0]
        if sslmode in ("require", "verify-ca", "verify-full"):
            # Create SSL context for secure connection
            ssl_context = ssl.create_default_context()
            ssl_context.check_hostname = False
            ssl_context.verify_mode = ssl.CERT_NONE
            connect_args["ssl"] = ssl_context

    # Rebuild URL without sslmode
    new_query = urlencode({k: v[0] for k, v in query_params.items()})
    cleaned_url = urlunparse((
        parsed.scheme,
        parsed.netloc,
        parsed.path,
        parsed.params,
        new_query,
        parsed.fragment,
    ))

    return cleaned_url, connect_args


# Load DATABASE_URL from settings (which loads from .env)
from core.config import settings

_raw_url = settings.DATABASE_URL
DATABASE_URL, _connect_args = _prepare_database_url(_raw_url)

# Create async engine
engine = create_async_engine(
    DATABASE_URL,
    echo=False,  # Set to True for SQL logging during development
    pool_size=5,
    max_overflow=10,
    pool_pre_ping=True,  # Verify connections before using
    connect_args=_connect_args,
)

# Session factory
async_session_maker = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# Base class for models
Base = declarative_base()


async def init_db():
    """
    Initialize database tables.

    Call this on application startup to create tables if they don't exist.
    """
    async with engine.begin() as conn:
        # Import models to ensure they're registered
        from . import models  # noqa: F401
        await conn.run_sync(Base.metadata.create_all)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency that provides a database session.

    Usage in FastAPI:
        @app.get("/items")
        async def get_items(db: AsyncSession = Depends(get_db)):
            ...
    """
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_db_context() -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager for database session.

    Usage:
        async with get_db_context() as db:
            result = await db.execute(...)
    """
    async with async_session_maker() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()
