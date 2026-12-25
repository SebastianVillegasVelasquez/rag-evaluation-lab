import asyncio
import logging
from collections.abc import Awaitable, Callable, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Protocol

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.job_store import JobError
from rag_system.locks import INDEX_LOCK, RUNNER_LOCK, hold_lock

logger = logging.getLogger(__name__)


class RunnableJob(Protocol):
    id: int
    created_at: datetime
    cancel_requested: bool


class RunnableJobStore[J: RunnableJob](Protocol):
    async def next_queued(self) -> J | None: ...
    async def get(self, job_id: int) -> J | None: ...
    async def start(self, job_id: int) -> bool: ...
    async def finish(
        self,
        job_id: int,
        status: str,
        error_code: str | None = None,
        error_message: str | None = None,
    ) -> None: ...
    async def fail_interrupted(self) -> None: ...


@dataclass(frozen=True, slots=True)
class JobQueue[J: RunnableJob]:
    """Where some jobs wait, and what to do with each one."""

    store: RunnableJobStore[J]
    # Returns the status that the job ends with.
    run: Callable[[J], Awaitable[str]]


class JobRunner:
    """Runs the jobs one at a time, in the background of the API.

    If the API has several processes, a lock chooses the one that runs them.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        queues: Sequence[JobQueue],
        poll_seconds: float = 2,
    ) -> None:
        self._engine = engine
        self._queues = queues
        self._poll_seconds = poll_seconds
        self._task: asyncio.Task[None] | None = None

    def start(self) -> None:
        self._task = asyncio.create_task(self._run_forever())

    async def stop(self) -> None:
        """Does not wait for the job in progress, which fails at the next start."""
        if self._task:
            self._task.cancel()
            await asyncio.wait({self._task})

    async def _run_forever(self) -> None:
        while True:
            try:
                await self._lead()
            except Exception:
                logger.exception("The runner of the jobs failed. It starts again")
            await asyncio.sleep(self._poll_seconds)

    async def _lead(self) -> None:
        async with hold_lock(self._engine, RUNNER_LOCK) as lock:
            if lock is None:
                return
            for queue in self._queues:
                await queue.store.fail_interrupted()
            while True:
                # It raises if the connection, and with it the lock, was lost.
                await lock.scalar(select(1))
                if not await self._run_next():
                    await asyncio.sleep(self._poll_seconds)

    async def _run_next(self) -> bool:
        """Returns False if there was nothing to do, or the index was busy."""
        waiting = [
            (job, queue)
            for queue in self._queues
            if (job := await queue.store.next_queued())
        ]
        if not waiting:
            return False
        job, queue = min(waiting, key=lambda item: item[0].created_at)
        async with hold_lock(self._engine, INDEX_LOCK) as lock:
            if lock is None:
                return False
            await self._supervise(job, queue)
        return True

    async def _supervise(self, job: RunnableJob, queue: JobQueue) -> None:
        """Runs a job until it ends or the operator cancels it."""
        if not await queue.store.start(job.id):
            return
        task = asyncio.ensure_future(queue.run(job))
        try:
            while not task.done():
                await asyncio.wait({task}, timeout=self._poll_seconds)
                current = await queue.store.get(job.id)
                if current is None or current.cancel_requested:
                    break
        finally:
            # It does nothing if the job has already ended.
            task.cancel()
            await asyncio.wait({task})
        await save_result(job, queue, task)


async def save_result(
    job: RunnableJob, queue: JobQueue, task: asyncio.Future[str]
) -> None:
    if task.cancelled():
        await queue.store.finish(job.id, "cancelled")
    elif error := task.exception():
        logger.error("Job %s failed", job.id, exc_info=error)
        code = error.code if isinstance(error, JobError) else "internal"
        message = f"{type(error).__name__}: {error}"[:2000]
        await queue.store.finish(job.id, "failed", code, message)
    else:
        await queue.store.finish(job.id, task.result())
