import asyncio
from dataclasses import replace

import httpx
import pytest
from fakes import FakeEmbedder, FakeLanguageModel
from groq import RateLimitError

from rag_system import evaluation_job
from rag_system.chunking import CONFIGURATIONS
from rag_system.documents import Document
from rag_system.evaluation_job import EvaluationJobHandler
from rag_system.ingestion import index_document
from rag_system.job_runner import JobQueue, JobRunner
from rag_system.judge import Judgement
from rag_system.repository import ChunkRepository
from rag_system.retrieval import Retriever

pytestmark = pytest.mark.integration

ID = "simple-512-30"
GOOD = {
    "faithfulness": 1.0,
    "answer_relevancy": 1.0,
    "context_precision": 1.0,
    "context_recall": 1.0,
}
NO_QUOTA = RateLimitError(
    "no quota",
    response=httpx.Response(429, request=httpx.Request("POST", "http://x")),
    body=None,
)


class FakeJudge:
    """Scores every answer the same, unless something else is asked for."""

    def __init__(self):
        self.questions = []
        self.error = None
        self.is_slow = False

    async def score(self, question, **_):
        self.questions.append(question)
        if self.is_slow:
            await asyncio.Event().wait()
        if self.error:
            raise self.error
        return Judgement(GOOD, None)


class FakeReranker:
    def score(self, question, texts):
        return [0.9 for _ in texts]


@pytest.fixture
async def index(engine):
    await index_document(
        Document("a.md", "About GIN"),
        CONFIGURATIONS[ID],
        ChunkRepository(engine, ID),
        FakeEmbedder(),
    )


@pytest.fixture
def judge():
    return FakeJudge()


@pytest.fixture
async def runner(app, engine, judge, monkeypatch):
    """Runs the evaluations with a language model that spends nothing."""
    monkeypatch.setattr(
        evaluation_job, "build_llm", lambda settings: FakeLanguageModel("Use GIN [f1].")
    )
    store = app.state.evaluation_store
    handler = EvaluationJobHandler(
        engine,
        app.state.settings,
        Retriever(None, FakeEmbedder(), FakeReranker(), 5, 3),
        store,
        load_judge=lambda settings, embedder, context_judge: judge,
    )
    runner = JobRunner(engine, [JobQueue(store, handler.run)], poll_seconds=0.02)
    runner.start()
    yield runner
    await runner.stop()


async def start(client, **changes):
    body = {"configuration_ids": [ID], "question_limit": 2, **changes}
    return await client.post("/evaluations", json=body)


async def wait_for(client, status):
    async with asyncio.timeout(5):
        while True:
            evaluation = (await client.get("/evaluations")).json()[0]
            if evaluation["status"] == status:
                return evaluation
            await asyncio.sleep(0.02)


async def test_the_golden_set_says_what_an_evaluation_costs(client):
    golden_set = (await client.get("/golden-set")).json()
    assert golden_set["question_count"] == 30
    assert golden_set["llm_calls_per_question"] == {"llm": 10, "ranges": 6}


async def test_an_evaluation_runs_in_the_background(client, index, runner, judge):
    response = await start(client)
    assert response.status_code == 202
    assert response.json()[0]["question_count"] == 2

    evaluation = await wait_for(client, "completed")
    assert (evaluation["answered_count"], evaluation["verdict"]) == (2, "pass")
    assert len(judge.questions) == 2


async def test_the_ranges_receive_the_evidence_of_the_questions(
    client, index, runner, judge
):
    await start(client, context_judge="ranges")
    evaluation = await wait_for(client, "completed")
    assert evaluation["context_judge"] == "ranges"
    assert all(question.evidence for question in judge.questions)


async def test_only_what_is_indexed_can_be_evaluated(client):
    response = await start(client)
    assert response.status_code == 422
    assert (await client.get("/evaluations")).json() == []


async def test_a_configuration_is_not_evaluated_twice_at_once(client, index):
    assert (await start(client)).status_code == 202
    assert (await start(client)).status_code == 409


async def test_an_evaluation_that_waits_is_cancelled_at_once(client, index):
    [evaluation] = (await start(client)).json()
    response = await client.post(f"/evaluations/{evaluation['id']}/cancel")
    assert response.json()["status"] == "cancelled"
    again = await client.post(f"/evaluations/{evaluation['id']}/cancel")
    assert again.status_code == 409


async def test_a_running_evaluation_can_be_cancelled(client, index, runner, judge):
    judge.is_slow = True
    [evaluation] = (await start(client)).json()
    await wait_for(client, "running")
    await client.post(f"/evaluations/{evaluation['id']}/cancel")
    cancelled = await wait_for(client, "cancelled")
    assert cancelled["failure_reason"] is None


async def test_an_evaluation_without_quota_can_be_completed(
    client, index, runner, judge
):
    judge.error = NO_QUOTA
    [evaluation] = (await start(client)).json()
    assert (await wait_for(client, "failed"))["failure_reason"] == "llm_quota"

    judge.error = None
    response = await client.post(f"/evaluations/{evaluation['id']}/retry")
    assert response.json()["status"] == "queued"
    assert (await wait_for(client, "completed"))["answered_count"] == 2
    again = await client.post(f"/evaluations/{evaluation['id']}/retry")
    assert again.status_code == 409


async def test_a_changed_setup_is_not_completed(client, app, index):
    [evaluation] = (await start(client)).json()
    await client.post(f"/evaluations/{evaluation['id']}/cancel")
    app.state.settings = app.state.settings.model_copy(update={"llm_model": "other"})
    response = await client.post(f"/evaluations/{evaluation['id']}/retry")
    assert response.status_code == 409


async def test_the_setup_is_checked_again_when_it_starts(client, app, index, runner):
    store = app.state.evaluation_store
    [evaluation] = (await start(client)).json()
    await wait_for(client, "completed")
    setup = (await store.get(evaluation["id"])).setup
    await store.enqueue([replace(setup, golden_set_version="old")])
    assert (await wait_for(client, "failed"))["failure_reason"] == "setup_changed"


async def test_the_command_line_is_not_interrupted(client, app, index):
    """The API only stops, or takes for interrupted, what it runs itself."""
    store = app.state.evaluation_store
    [queued] = (await start(client)).json()
    setup = (await store.get(queued["id"])).setup
    await store.start(queued["id"])
    in_console = await store.create(setup)

    await store.fail_interrupted()
    assert (await store.get(queued["id"])).failure_reason == "interrupted"
    assert (await store.get(in_console)).status == "running"
    response = await client.post(f"/evaluations/{in_console}/cancel")
    assert response.status_code == 409


async def test_starting_needs_the_operator_key(client):
    client.headers["Authorization"] = "Bearer wrong"
    assert (await start(client)).status_code == 401
    assert (await client.get("/evaluations")).status_code == 200
    assert (await client.get("/golden-set")).status_code == 200
