"""Async MongoDB client and database handle via Motor."""

from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase

from api_gateway.core.config import settings

_client: AsyncIOMotorClient | None = None


def get_mongo_client() -> AsyncIOMotorClient:
    """Return the singleton Motor client, creating it on first call.

    Motor manages its own connection pool internally, so a single client
    instance is shared across the entire application lifetime.
    """
    global _client
    if _client is None:
        _client = AsyncIOMotorClient(settings.mongo_url)
    return _client


def get_mongo_db() -> AsyncIOMotorDatabase:
    """FastAPI dependency — returns the primary MongoDB database handle."""
    return get_mongo_client()[settings.mongo_db]


async def close_mongo_connection() -> None:
    """Close the Motor client; must be called during application shutdown."""
    global _client
    if _client is not None:
        _client.close()
        _client = None
