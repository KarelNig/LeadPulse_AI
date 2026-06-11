"""Alembic environment configuration for async SQLAlchemy + asyncpg."""

import asyncio
import sys
from logging.config import fileConfig

from sqlalchemy import pool
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from alembic import context

# ------------------------------------------------------------------ #
# Project imports                                                      #
# ------------------------------------------------------------------ #
from api_gateway.core.config import settings
from api_gateway.models.base import Base

# Side-effect import: registers TargetORM and LeadORM with Base.metadata
# so Alembic autogenerate can detect all tables.
import api_gateway.models.domain  # noqa: F401

# ------------------------------------------------------------------ #
# Alembic config                                                       #
# ------------------------------------------------------------------ #
config = context.config

# Inject the database URL from our Settings object, overriding the
# empty placeholder in alembic.ini.  This is the single source of truth
# for the connection string across the entire project.
config.set_main_option("sqlalchemy.url", settings.database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# TargetORM and LeadORM are now registered here via the side-effect import.
target_metadata = Base.metadata


# ------------------------------------------------------------------ #
# Offline mode — generates a SQL script without a live connection     #
# ------------------------------------------------------------------ #


def run_migrations_offline() -> None:
    """Emit migration SQL to stdout without connecting to the database.

    Useful for reviewing or applying changes in environments where a direct
    DB connection is not available (e.g. CI pipelines, DBA reviews).
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


# ------------------------------------------------------------------ #
# Online mode — connects to the live database and applies migrations  #
# ------------------------------------------------------------------ #


def do_run_migrations(connection: Connection) -> None:
    """Configure the Alembic context with an active connection and run."""
    context.configure(connection=connection, target_metadata=target_metadata)
    with context.begin_transaction():
        context.run_migrations()


async def run_async_migrations() -> None:
    """Create an async engine, open a connection, and apply migrations.

    Uses NullPool so no connections are held open after the migration
    completes — safe for one-shot CLI invocations.
    """
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)

    await connectable.dispose()


def run_migrations_online() -> None:
    """Entry point for online migration mode; drives the async runner.

    On Windows the default ProactorEventLoop is incompatible with asyncpg;
    switching to SelectorEventLoop resolves the ConnectionResetError.
    """
    if sys.platform == "win32":
        asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
    asyncio.run(run_async_migrations())


# ------------------------------------------------------------------ #
# Dispatch                                                             #
# ------------------------------------------------------------------ #

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
