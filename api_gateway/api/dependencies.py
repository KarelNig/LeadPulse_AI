"""FastAPI request-scoped dependencies."""

from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession

from api_gateway.database.postgres import AsyncSessionFactory


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """Yield a transactional async database session for the duration of a request.

    Commits on clean exit, rolls back on any unhandled exception, and closes
    the session unconditionally when the request is done.
    """
    async with AsyncSessionFactory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
