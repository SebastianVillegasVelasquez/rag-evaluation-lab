"""Compares the index of production with the folder of the documents."""

import asyncio
from dataclasses import asdict, dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import (
    Column,
    DateTime,
    Identity,
    Integer,
    Table,
    func,
    insert,
    select,
)
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.chunking import PRODUCTION
from rag_system.database import metadata
from rag_system.documents import DocumentError, DocumentFolder
from rag_system.ingestion import detect_change
from rag_system.job_store import Job, JobError, JobStatus
from rag_system.repository import ChunkRepository

Severity = Literal["ok", "warning", "critical"]
SEVERITIES: list[Severity] = ["ok", "warning", "critical"]
CheckName = Literal[
    "orphan_chunks",
    "repeated_chunks",
    "outdated_documents",
    "unindexed_documents",
    "other_model_chunks",
]

# Some titles are the same in many documents, so a few repeated chunks are normal.
REPEATED_WARNING_SHARE = 0.05
REPEATED_CRITICAL_SHARE = 0.20

INDEX_MEASUREMENTS = Table(
    "index_measurements",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("measured_at", DateTime(timezone=True), server_default=func.now()),
    Column("total_chunks", Integer, nullable=False),
    Column("orphan_chunks", Integer, nullable=False),
    Column("repeated_chunks", Integer, nullable=False),
    Column("outdated_documents", Integer, nullable=False),
    Column("unindexed_documents", Integer, nullable=False),
    Column("other_model_chunks", Integer, nullable=False),
)


@dataclass(frozen=True, slots=True)
class IndexMeasurement:
    total_chunks: int
    # Their document is no longer in the folder.
    orphan_chunks: int
    repeated_chunks: int
    # Modified after they were indexed.
    outdated_documents: int
    unindexed_documents: int
    # Vectors of different models cannot be compared.
    other_model_chunks: int


@dataclass(frozen=True, slots=True)
class Check:
    name: CheckName
    count: int
    severity: Severity


@dataclass(frozen=True, slots=True)
class IndexHealth:
    measured_at: datetime
    total_chunks: int
    # The worst of the checks.
    severity: Severity
    checks: list[Check]


def judge_measurement(measurement: IndexMeasurement) -> list[Check]:
    """Decides which of the numbers need attention."""
    severity_if_any: dict[CheckName, Severity] = {
        "orphan_chunks": "warning",
        "repeated_chunks": judge_repeated(measurement),
        "outdated_documents": "warning",
        "unindexed_documents": "warning",
        "other_model_chunks": "critical",
    }
    checks = []
    for name, severity in severity_if_any.items():
        count = getattr(measurement, name)
        checks.append(Check(name, count, severity if count else "ok"))
    return checks


def judge_repeated(measurement: IndexMeasurement) -> Severity:
    share = measurement.repeated_chunks / max(measurement.total_chunks, 1)
    if share > REPEATED_CRITICAL_SHARE:
        return "critical"
    return "warning" if share > REPEATED_WARNING_SHARE else "ok"


class IndexHealthStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def save(self, measurement: IndexMeasurement) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                insert(INDEX_MEASUREMENTS).values(asdict(measurement))
            )

    async def get_latest(self) -> IndexHealth | None:
        query = select(INDEX_MEASUREMENTS).order_by(INDEX_MEASUREMENTS.c.id.desc())
        async with self._engine.connect() as connection:
            row = (await connection.execute(query.limit(1))).first()
        if row is None:
            return None
        _, measured_at, *numbers = row
        measurement = IndexMeasurement(*numbers)
        checks = judge_measurement(measurement)
        return IndexHealth(
            measured_at=measured_at,
            total_chunks=measurement.total_chunks,
            severity=max((check.severity for check in checks), key=SEVERITIES.index),
            checks=checks,
        )


@dataclass(frozen=True, slots=True)
class IndexCheckJobHandler:
    """Measures the index. It only reads, and the ingestion fixes what is wrong."""

    folder: DocumentFolder
    repository: ChunkRepository
    embedding_model: str
    store: IndexHealthStore

    async def run(self, job: Job) -> JobStatus:
        """
        Raises:
            JobError: If the folder is empty.
        """
        document_ids, _ = await asyncio.to_thread(self.folder.list_ids)
        if not document_ids:
            # Otherwise, with a wrong folder every chunk would be an orphan.
            raise JobError("empty_folder", "The folder has no documents")

        changes = [await self._detect_change(id) for id in document_ids]
        chunks = await self.repository.count_chunks(document_ids, self.embedding_model)
        await self.store.save(
            IndexMeasurement(
                total_chunks=chunks.total,
                orphan_chunks=chunks.orphan,
                repeated_chunks=chunks.repeated,
                outdated_documents=changes.count("modified"),
                unindexed_documents=changes.count("new"),
                other_model_chunks=chunks.other_model,
            )
        )
        return "completed"

    async def _detect_change(self, document_id: str) -> str | None:
        """Returns None if the document cannot be read, which the ingestion reports."""
        try:
            document = await asyncio.to_thread(self.folder.read, document_id)
        except DocumentError:
            return None
        chunks = await asyncio.to_thread(PRODUCTION.split, document)
        return await detect_change(
            document_id, chunks, self.repository, self.embedding_model
        )
