"""What a job does with every document, in each configuration."""

from collections import defaultdict
from collections.abc import Collection, Sequence
from dataclasses import asdict, dataclass
from typing import Literal

from sqlalchemy import Column, ForeignKey, Integer, Table, Text, func, insert, select
from sqlalchemy import update as update_table
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from rag_system.database import metadata

DocumentStatus = Literal[
    "pending", "indexed", "unchanged", "deleted", "skipped", "failed"
]
# Deleted means that it is no longer in the folder, removed from the index or not.
DocumentChange = Literal["new", "modified", "unchanged", "deleted"]

JOB_DOCUMENTS = Table(
    "job_documents",
    metadata,
    Column("job_id", ForeignKey("jobs.id", ondelete="CASCADE"), primary_key=True),
    Column("document_id", Text, primary_key=True),
    Column("configuration_id", Text, primary_key=True),
    Column("status", Text, nullable=False),
    Column("change", Text),
    Column("chunk_count", Integer),
    Column("error_code", Text),
    Column("error_message", Text),
)


@dataclass(frozen=True, slots=True)
class JobDocument:
    job_id: int
    document_id: str
    configuration_id: str
    status: DocumentStatus = "pending"
    change: DocumentChange | None = None
    chunk_count: int | None = None
    error_code: str | None = None
    error_message: str | None = None


@dataclass(slots=True)
class DocumentCounts:
    """Each document counts once per configuration."""

    total: int = 0
    pending: int = 0
    failed: int = 0
    skipped: int = 0
    new: int = 0
    modified: int = 0
    unchanged: int = 0
    deleted: int = 0


async def insert_documents(
    connection: AsyncConnection, documents: Sequence[JobDocument]
) -> None:
    await connection.execute(
        insert(JOB_DOCUMENTS), [asdict(document) for document in documents]
    )


class JobDocumentStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def add(self, documents: Sequence[JobDocument]) -> None:
        async with self._engine.begin() as connection:
            await insert_documents(connection, documents)

    async def update(self, document: JobDocument) -> None:
        columns = JOB_DOCUMENTS.c
        async with self._engine.begin() as connection:
            await connection.execute(
                update_table(JOB_DOCUMENTS)
                .where(columns.job_id == document.job_id)
                .where(columns.document_id == document.document_id)
                .where(columns.configuration_id == document.configuration_id)
                .values(asdict(document))
            )

    async def retry_failed(self, job_id: int) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(
                update_table(JOB_DOCUMENTS)
                .where(JOB_DOCUMENTS.c.job_id == job_id)
                .where(JOB_DOCUMENTS.c.status == "failed")
                .values(status="pending", error_code=None, error_message=None)
            )

    async def list_all(self, job_id: int) -> list[JobDocument]:
        """Those of the same document are together."""
        columns = JOB_DOCUMENTS.c
        query = (
            select(JOB_DOCUMENTS)
            .where(columns.job_id == job_id)
            .order_by(columns.document_id, columns.configuration_id)
        )
        async with self._engine.connect() as connection:
            return [JobDocument(*row) for row in await connection.execute(query)]

    async def count(self, job_ids: Collection[int]) -> dict[int, DocumentCounts]:
        columns = JOB_DOCUMENTS.c
        query = (
            select(columns.job_id, columns.status, columns.change, func.count())
            .where(columns.job_id.in_(job_ids))
            .group_by(columns.job_id, columns.status, columns.change)
        )
        counts = defaultdict(DocumentCounts)
        async with self._engine.connect() as connection:
            for job_id, status, change, amount in await connection.execute(query):
                job_counts = counts[job_id]
                job_counts.total += amount
                if status in ("pending", "failed", "skipped"):
                    setattr(job_counts, status, getattr(job_counts, status) + amount)
                if change:
                    setattr(job_counts, change, getattr(job_counts, change) + amount)
        return counts
