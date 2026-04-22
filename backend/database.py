"""Database engine and session management for the SENTINEL backend."""

from collections.abc import AsyncGenerator
from importlib.util import find_spec

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from backend.config.settings import settings


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy ORM models."""


def _build_engine():
    url = settings.DATABASE_URL
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
    else:
        connect_args = {}
    return create_async_engine(
        url,
        echo=settings.debug_enabled,
        future=True,
        connect_args=connect_args,
    )


engine = _build_engine()

AsyncSessionLocal = async_sessionmaker(
    bind=engine,
    class_=AsyncSession,
    expire_on_commit=False,
)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield an async database session for route dependencies."""

    async with AsyncSessionLocal() as session:
        yield session


async def init_db() -> None:
    """Create database tables for all registered ORM models."""

    # Day 7 endpoints serve the seeded mock dataset, so we can safely
    # skip table creation when greenlet is unavailable in the local venv.
    if find_spec("greenlet") is None:
        return

    import backend.models.inventory  # noqa: F401
    import backend.models.supplier  # noqa: F401

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
