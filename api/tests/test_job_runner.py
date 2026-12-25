import asyncio

import pytest

from rag_system.job_runner import JobQueue, JobRunner
from rag_system.job_store import JobError, JobStore
from rag_system.locks import INDEX_LOCK, hold_lock

pytestmark = pytest.mark.integration


@pytest.fixture
def jobs(engine):
    return JobStore(engine)


@pytest.fixture
async def start_runner(engine, jobs):
    runners = []

    def start(run_job):
        runner = JobRunner(engine, [JobQueue(jobs, run_job)], poll_seconds=0.02)
        runner.start()
        runners.append(runner)
        return runner

    yield start
    for runner in runners:
        await runner.stop()


async def create_job(jobs):
    return await jobs.create("ingestion", ["simple-512-30"], delete_missing=False)


async def wait_for(jobs, job_id, status):
    async with asyncio.timeout(5):
        while (job := await jobs.get(job_id)).status != status:
            await asyncio.sleep(0.01)
    return job


async def succeed(job):
    return "completed"


async def never_end(job):
    await asyncio.Event().wait()


async def test_a_job_runs_when_its_turn_comes(jobs, start_runner):
    job = await create_job(jobs)
    start_runner(succeed)
    finished = await wait_for(jobs, job.id, "completed")
    assert finished.started_at <= finished.finished_at


@pytest.mark.parametrize(
    ("error", "code"),
    [(JobError("empty_folder", "Empty"), "empty_folder"), (KeyError("x"), "internal")],
)
async def test_a_failure_does_not_stop_the_runner(jobs, start_runner, error, code):
    async def fail_once(job):
        if job.id == first.id:
            raise error
        return "completed"

    first = await create_job(jobs)
    start_runner(fail_once)
    assert (await wait_for(jobs, first.id, "failed")).error_code == code
    second = await create_job(jobs)
    await wait_for(jobs, second.id, "completed")


async def test_a_running_job_can_be_cancelled(jobs, start_runner):
    job = await create_job(jobs)
    start_runner(never_end)
    await wait_for(jobs, job.id, "running")
    await jobs.cancel(job.id)
    await wait_for(jobs, job.id, "cancelled")


async def test_an_interrupted_job_fails_at_the_next_start(jobs, start_runner):
    job = await create_job(jobs)
    runner = start_runner(never_end)
    await wait_for(jobs, job.id, "running")
    await runner.stop()
    assert (await jobs.get(job.id)).status == "running"

    start_runner(succeed)
    assert (await wait_for(jobs, job.id, "failed")).error_code == "interrupted"


async def test_only_one_runner_works(jobs, start_runner):
    started = []

    async def record(job):
        started.append(job.id)
        await asyncio.sleep(0.1)
        return "completed"

    start_runner(record)
    start_runner(record)
    job = await create_job(jobs)
    await wait_for(jobs, job.id, "completed")
    assert started == [job.id]


async def test_the_oldest_job_of_every_queue_is_the_first(engine, jobs):
    class JobsOfKind(JobStore):
        def __init__(self, kind):
            super().__init__(engine)
            self.kind = kind

        async def next_queued(self):
            [job] = await self.list_recent([self.kind], limit=1)
            return job if job.status == "queued" else None

    started = []

    async def record(job):
        started.append(job.kind)
        return "completed"

    await jobs.create("index_check", ["simple-512-30"])
    last = await create_job(jobs)
    queues = [
        JobQueue(JobsOfKind("ingestion"), record),
        JobQueue(JobsOfKind("index_check"), record),
    ]
    runner = JobRunner(engine, queues, poll_seconds=0.02)
    runner.start()
    await wait_for(jobs, last.id, "completed")
    await runner.stop()
    assert started == ["index_check", "ingestion"]


async def test_a_job_waits_while_the_command_line_changes_the_index(
    engine, jobs, start_runner
):
    async with hold_lock(engine, INDEX_LOCK):
        job = await create_job(jobs)
        start_runner(succeed)
        await asyncio.sleep(0.1)
        assert (await jobs.get(job.id)).status == "queued"
    await wait_for(jobs, job.id, "completed")
