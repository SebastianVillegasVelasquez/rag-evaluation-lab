"""The work requested by the operator, which waits in the database for its turn."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    DateTime,
    Identity,
    Integer,
    Select,
    Table,
    Text,
    false,
    func,
    insert,
    select,
    update,
)
from sqlalchemy.ext.asyncio import AsyncConnection, AsyncEngine

from rag_system.database import metadata
from rag_system.locks import NEW_JOB_LOCK

# An ingestion reads the whole folder, and "document" only one.
JobKind = Literal["ingestion", "document", "index_check"]
JobStatus = Literal[
    "queued", "running", "completed", "completed_with_errors", "failed", "cancelled"
]

JOBS = Table(
    "jobs",
    metadata,
    Column("id", Integer, Identity(), primary_key=True),
    Column("kind", Text, nullable=False),
    Column("status", Text, nullable=False, server_default="queued"),
    Column("configuration_ids", JSON, nullable=False),
    Column("delete_missing", Boolean, nullable=False),
    Column("cancel_requested", Boolean, nullable=False, server_default=false()),
    Column("created_at", DateTime(timezone=True), server_default=func.now()),
    Column("started_at", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    Column("error_code", Text),
    Column("error_message", Text),
)


class JobError(Exception):
    """A job cannot continue. The code identifies the reason."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


class JobConflictError(Exception):
    """The state of the jobs does not allow what was requested."""


@dataclass(frozen=True, slots=True)
class Job:
    id: int
    kind: JobKind
    status: JobStatus
    configuration_ids: list[str]
    delete_missing: bool
    cancel_requested: bool
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error_code: str | None
    error_message: str | None


async def insert_job(
    connection: AsyncConnection,
    kind: JobKind,
    configuration_ids: Sequence[str],
    delete_missing: bool = False,
) -> Job:
    """Adds a job to the queue. It can start when the transaction ends."""
    created = await connection.execute(
        insert(JOBS)
        .values(
            kind=kind,
            configuration_ids=list(configuration_ids),
            delete_missing=delete_missing,
        )
        .returning(JOBS)
    )
    return Job(*created.one())


class JobStore:
    def __init__(self, engine: AsyncEngine) -> None:
        self._engine = engine

    async def create(
        self,
        kind: JobKind,
        configuration_ids: Sequence[str],
        delete_missing: bool = False,
    ) -> Job:
        """Adds a job to the queue.

        Raises:
            JobConflictError: If another one of the same kind has not finished.
        """
        async with self._engine.begin() as connection:
            # Without it, two simultaneous requests could both find no active job.
            await connection.execute(select(func.pg_advisory_xact_lock(NEW_JOB_LOCK)))
            active_id = await connection.scalar(
                select(JOBS.c.id)
                .where(JOBS.c.kind == kind)
                .where(JOBS.c.status.in_(["queued", "running"]))
            )
            if active_id is not None:
                raise JobConflictError(f"Job {active_id} has not finished yet")
            return await insert_job(connection, kind, configuration_ids, delete_missing)

    async def get(self, job_id: int) -> Job | None:
        jobs = await self._list(select(JOBS).where(JOBS.c.id == job_id))
        return jobs[0] if jobs else None

    async def list_recent(self, kinds: Collection[JobKind], limit: int) -> list[Job]:
        """The most recent one first."""
        query = select(JOBS).where(JOBS.c.kind.in_(kinds)).order_by(JOBS.c.id.desc())
        return await self._list(query.limit(limit))

    async def next_queued(self) -> Job | None:
        """The one that has waited the longest."""
        query = select(JOBS).where(JOBS.c.status == "queued").order_by(JOBS.c.id)
        jobs = await self._list(query.limit(1))
        return jobs[0] if jobs else None

    async def start(self, job_id: int) -> bool:
        """Returns False if the job was cancelled just before."""
        return await self._update(
            job_id,
            "queued",
            status="running",
            started_at=func.now(),
            finished_at=None,
            error_code=None,
            error_message=None,
        )

    async def finish(
        self,
        job_id: int,
        status: JobStatus,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None:
        await self._update(
            job_id,
            status=status,
            finished_at=func.now(),
            error_code=error_code,
            error_message=error_message,
        )

    async def cancel(self, job_id: int) -> None:
        """Cancels a job that waits, or asks the runner to stop it.

        Raises:
            JobConflictError: If it has already finished.
        """
        if await self._update(
            job_id, "queued", status="cancelled", finished_at=func.now()
        ):
            return
        if not await self._update(job_id, "running", cancel_requested=True):
            raise JobConflictError(f"Job {job_id} has already finished")

    async def retry(self, job_id: int) -> None:
        """Puts a job that ended with errors back in the queue.

        Raises:
            JobConflictError: If it did not end with errors.
        """
        for status in ("completed_with_errors", "failed"):
            if await self._update(
                job_id, status, status="queued", cancel_requested=False
            ):
                return
        raise JobConflictError(f"Job {job_id} did not end with errors")

    async def fail_interrupted(self) -> None:
        """Fails the jobs that were running in a process that no longer exists."""
        for job in await self._list(select(JOBS).where(JOBS.c.status == "running")):
            await self.finish(
                job.id, "failed", "interrupted", "The server was restarted"
            )

    async def _list(self, query: Select) -> list[Job]:
        async with self._engine.connect() as connection:
            return [Job(*row) for row in await connection.execute(query)]

    async def _update(
        self, job_id: int, current_status: JobStatus | None = None, **values
    ) -> bool:
        """Changes a job, if it has the expected status. Tells whether it did."""
        query = update(JOBS).where(JOBS.c.id == job_id).values(**values)
        if current_status:
            query = query.where(JOBS.c.status == current_status)
        async with self._engine.begin() as connection:
            result = await connection.execute(query)
        return result.rowcount > 0
