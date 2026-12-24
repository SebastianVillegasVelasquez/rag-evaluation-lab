import asyncio
import logging
from dataclasses import asdict

from sqlalchemy import Column, DateTime, Identity, Integer, Table, Text, func, insert
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.answering import QueryOutcome
from rag_system.database import metadata

logger = logging.getLogger(__name__)

QUERIES = Table(
    "queries",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
    Column("status", Text, nullable=False),
    Column("latency_ms", Integer, nullable=False),
    Column("chunk_count", Integer),
)


class QueryLog:
    """Stores how every query went, without making the visitor wait."""

    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine
        self._pending: set[asyncio.Task[None]] = set()

    def record(self, outcome: QueryOutcome) -> None:
        """Stores it in the background: nothing can wait once the visitor leaves."""
        task = asyncio.create_task(self._save(outcome))
        self._pending.add(task)
        task.add_done_callback(self._pending.discard)

    async def flush(self) -> None:
        """Waits for what is still being stored."""
        await asyncio.gather(*self._pending)

    async def _save(self, outcome: QueryOutcome) -> None:
        try:
            async with self._engine.begin() as connection:
                await connection.execute(insert(QUERIES).values(asdict(outcome)))
        except Exception:
            # A failure here must not affect the visitor.
            logger.exception("The query was not stored")
