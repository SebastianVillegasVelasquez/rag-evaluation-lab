from datetime import UTC, datetime, timedelta

import pytest
from sqlalchemy import insert

from rag_system.index_health import IndexMeasurement
from rag_system.query_log import QUERIES

pytestmark = pytest.mark.integration


async def add_query(engine, status, latency_ms, days_ago=0, chunk_count=3):
    async with engine.begin() as connection:
        await connection.execute(
            insert(QUERIES).values(
                status=status,
                latency_ms=latency_ms,
                chunk_count=chunk_count,
                created_at=datetime.now(UTC) - timedelta(days=days_ago),
            )
        )


async def test_the_usage_counts_the_queries_of_the_period(client, engine):
    await add_query(engine, "answered", 1000)
    await add_query(engine, "answered", 3000, chunk_count=0)
    await add_query(engine, "failed", 9000, chunk_count=None)
    await add_query(engine, "cancelled", 9000, days_ago=6)
    await add_query(engine, "answered", 9000, days_ago=7)

    usage = (await client.get("/usage")).json()
    daily = usage.pop("daily")
    assert usage == {
        "queries": 4,
        "failed": 1,
        "cancelled": 1,
        "without_chunks": 1,
        "latency": {"median": 2000, "p95": 2900},
    }
    assert [day["queries"] for day in daily] == [1, 0, 0, 0, 0, 0, 3]
    assert daily[0]["latency"] is None
    assert daily[-1]["latency"] == {"median": 2000, "p95": 2900}
    assert daily[-1]["day"] == datetime.now(UTC).date().isoformat()


async def test_without_queries_there_is_no_latency(client):
    usage = (await client.get("/usage?days=1")).json()
    assert (usage["queries"], usage["latency"], len(usage["daily"])) == (0, None, 1)
    assert (await client.get("/usage?days=91")).status_code == 422


async def test_the_index_is_checked_in_the_background(client, app):
    assert (await client.get("/index-health")).json() == {
        "health": None,
        "last_check": None,
    }
    response = await client.post("/index-health/checks")
    assert response.status_code == 202
    assert response.json()["last_check"]["status"] == "queued"
    assert (await client.post("/index-health/checks")).status_code == 409
    # It does not change the index, so it is not among those jobs.
    assert (await client.get("/jobs")).json() == []

    await app.state.index_health.save(IndexMeasurement(10, 1, 0, 0, 0, 0))
    health = (await client.get("/index-health")).json()["health"]
    assert (health["total_chunks"], health["severity"]) == (10, "warning")
    assert health["checks"][0] == {
        "name": "orphan_chunks",
        "count": 1,
        "severity": "warning",
    }


@pytest.mark.parametrize("path", ["/usage", "/index-health"])
async def test_the_overview_needs_the_operator_key(client, path):
    client.headers["Authorization"] = "Bearer wrong"
    assert (await client.get(path)).status_code == 401
