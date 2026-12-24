import pytest
from sqlalchemy import select

from rag_system.answering import QueryOutcome
from rag_system.query_log import QUERIES, QueryLog

pytestmark = pytest.mark.integration


async def test_the_outcome_is_stored(engine):
    query_log = QueryLog(engine)
    query_log.record(QueryOutcome("answered", latency_ms=1200, chunk_count=3))
    await query_log.flush()
    async with engine.connect() as connection:
        [row] = await connection.execute(select(QUERIES))
    assert (row.status, row.latency_ms, row.chunk_count) == ("answered", 1200, 3)
    assert row.created_at is not None


async def test_a_failure_to_store_does_not_raise(engine):
    query_log = QueryLog(engine)
    query_log.record(QueryOutcome(None, latency_ms=0, chunk_count=None))
    await query_log.flush()
