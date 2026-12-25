import asyncio
import logging
from collections.abc import Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.job_store import Job, JobError, JobStatus, JobStore
from rag_system.locks import INDEX_LOCK, RUNNER_LOCK, hold_lock

logger = logging.getLogger(__name__)


class JobRunner:
    """Runs the jobs one at a time, in the background of the API.

    If the API has several processes, a lock chooses the one that runs them.
    """

    def __init__(
        self,
        engine: AsyncEngine,
        jobs: JobStore,
        run_job: Callable[[Job], Awaitable[JobStatus]],
        poll_seconds: float = 2,
    ) -> None:
        self._engine = engine
        self._jobs = jobs
        self._run_job = run_job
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
            await self._jobs.fail_interrupted()
            while True:
                # It raises if the connection, and with it the lock, was lost.
                await lock.scalar(select(1))
                if not await self._run_next():
                    await asyncio.sleep(self._poll_seconds)

    async def _run_next(self) -> bool:
        """Returns False if there was nothing to do, or the index was busy."""
        job = await self._jobs.next_queued()
        if job is None:
            return False
        async with hold_lock(self._engine, INDEX_LOCK) as lock:
            if lock is None:
                return False
            await self._supervise(job)
        return True

    async def _supervise(self, job: Job) -> None:
        """Runs a job until it ends or the operator cancels it."""
        if not await self._jobs.start(job.id):
            return
        task = asyncio.ensure_future(self._run_job(job))
        try:
            while not task.done():
                await asyncio.wait({task}, timeout=self._poll_seconds)
                current = await self._jobs.get(job.id)
                if current is None or current.cancel_requested:
                    break
        finally:
            # It does nothing if the job has already ended.
            task.cancel()
            await asyncio.wait({task})
        await self._save_result(job, task)

    async def _save_result(self, job: Job, task: asyncio.Future[JobStatus]) -> None:
        if task.cancelled():
            await self._jobs.finish(job.id, "cancelled")
        elif error := task.exception():
            logger.error("Job %s failed", job.id, exc_info=error)
            code = error.code if isinstance(error, JobError) else "internal"
            message = f"{type(error).__name__}: {error}"[:2000]
            await self._jobs.finish(job.id, "failed", code, message)
        else:
            await self._jobs.finish(job.id, task.result())
