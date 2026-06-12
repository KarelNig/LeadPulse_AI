"""Database connections for ai_worker_competitors: PostgreSQL (SQLAlchemy) and MongoDB (Motor)."""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from ai_worker_competitors.core.config import settings

# ------------------------------------------------------------------ #
# PostgreSQL                                                           #
# ------------------------------------------------------------------ #

engine = create_async_engine(
    settings.database_url,
    pool_pre_ping=True,
)

AsyncSessionFactory: async_sessionmaker[AsyncSession] = async_sessionmaker(
    engine,
    autocommit=False,
    autoflush=False,
    expire_on_commit=False,
)

# ------------------------------------------------------------------ #
# MongoDB                                                              #
# ------------------------------------------------------------------ #

_mongo_client: AsyncIOMotorClient | None = None


def get_mongo_db() -> AsyncIOMotorDatabase:
    """Return the primary MongoDB database handle, creating the client on first call."""
    global _mongo_client
    if _mongo_client is None:
        _mongo_client = AsyncIOMotorClient(settings.mongo_url)
    return _mongo_client[settings.mongo_db]


async def close_mongo() -> None:
    """Close the Motor client; call once during worker shutdown."""
    global _mongo_client
    if _mongo_client is not None:
        _mongo_client.close()
        _mongo_client = None
