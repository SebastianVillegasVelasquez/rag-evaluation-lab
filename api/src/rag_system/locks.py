"""Locks of PostgreSQL, which also work between different processes."""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

# Any number is valid, as long as they are different.
RUNNER_LOCK = 7_410_001
INDEX_LOCK = 7_410_002
NEW_JOB_LOCK = 7_410_003


@asynccontextmanager
async def hold_lock(
    engine: AsyncEngine, key: int
) -> AsyncIterator[AsyncConnection | None]:
    """Takes a lock without waiting for it.

    Yields:
        The connection that holds the lock, or None if someone else has it.
    """
    async with engine.connect() as connection:
        await connection.execution_options(isolation_level="AUTOCOMMIT")
        try:
            is_free = await connection.scalar(select(func.pg_try_advisory_lock(key)))
            yield connection if is_free else None
        finally:
            # The lock belongs to the connection, so it must be closed for real.
            await connection.invalidate()
