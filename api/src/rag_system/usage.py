"""Summarizes the queries of the visitors."""

from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import ColumnElement, Date, cast, func, select
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.query_log import QUERIES


def latency_percentile(share: float) -> ColumnElement[float]:
    """Only of the queries that were answered: the others end earlier."""
    percentile = func.percentile_cont(share).within_group(QUERIES.c.latency_ms)
    return percentile.filter(QUERIES.c.status == "answered")


LATENCY = (latency_percentile(0.5), latency_percentile(0.95))


@dataclass(frozen=True, slots=True)
class Latency:
    """In milliseconds."""

    median: int
    # Of every 100 queries, 95 take less.
    p95: int


@dataclass(frozen=True, slots=True)
class DailyUsage:
    # In UTC.
    day: date
    queries: int
    latency: Latency | None


@dataclass(frozen=True, slots=True)
class Usage:
    queries: int
    failed: int
    # The visitor left before the end of the answer.
    cancelled: int
    # The search found nothing.
    without_chunks: int
    # None if no query was answered.
    latency: Latency | None
    daily: list[DailyUsage]


async def summarize_usage(engine: AsyncEngine, days: int) -> Usage:
    """Summarizes the last days, today included."""
    today = datetime.now(UTC).date()
    first_day = today - timedelta(days=days - 1)
    day = cast(func.timezone("UTC", QUERIES.c.created_at), Date)

    totals = select(
        func.count(),
        func.count().filter(QUERIES.c.status == "failed"),
        func.count().filter(QUERIES.c.status == "cancelled"),
        func.count().filter(QUERIES.c.chunk_count == 0),
        *LATENCY,
    ).where(day >= first_day)
    by_day = select(day, func.count(), *LATENCY).where(day >= first_day).group_by(day)
    async with engine.connect() as connection:
        *counts, median, p95 = (await connection.execute(totals)).one()
        rows = {row[0]: row for row in await connection.execute(by_day)}

    daily = []
    for number in range(days):
        current = first_day + timedelta(days=number)
        # A day without queries is also shown, so that the chart has no gaps.
        _, queries, *latency = rows.get(current, (current, 0, None, None))
        daily.append(DailyUsage(current, queries, read_latency(*latency)))
    return Usage(*counts, read_latency(median, p95), daily)


def read_latency(median: float | None, p95: float | None) -> Latency | None:
    if median is None or p95 is None:
        return None
    return Latency(round(median), round(p95))
