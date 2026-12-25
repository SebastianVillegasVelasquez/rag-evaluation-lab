import httpx
import pytest

from rag_system.api import create_app
from rag_system.evaluation_store import EvaluatedAnswer, EvaluationStore, Setup
from rag_system.events import Fragment
from rag_system.lab import get_store
from rag_system.settings import ApiSettings

pytestmark = pytest.mark.integration

SETUP = Setup(
    "simple-512-30", "abc", 2, "model", "embedder", "reranker", 5, 3, None, "llm"
)


def build_answer(question_id, recall):
    return EvaluatedAnswer(
        question_id=question_id,
        question="Which?",
        reference="A GIN index",
        answer="GIN",
        fragments=[Fragment(id="f1", document_id="a.md", text="GIN", score=0.9)],
        scores={
            "faithfulness": 0.85,
            "answer_relevancy": 1.0,
            "context_precision": 1.0,
            "context_recall": recall,
        },
        error="a detail of the server",
    )


@pytest.fixture
def store(engine):
    return EvaluationStore(engine)


@pytest.fixture
async def client(store):
    app = create_app(ApiSettings(llm_key="test", llm_model="test"))
    app.dependency_overrides[get_store] = lambda: store
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app), base_url="http://test/api/v1"
    ) as client:
        yield client


async def test_the_configurations_say_how_they_cut(client):
    configurations = (await client.get("/configurations")).json()
    assert len(configurations) == 8
    assert configurations[0] == {
        "id": "recursive-256-20",
        "size": 256,
        "overlap": 20,
        "is_production": True,
    }


async def test_an_evaluation_has_its_averages_and_its_verdict(client, store):
    evaluation_id = await store.create(SETUP)
    await store.save_answer(evaluation_id, build_answer("q1", recall=0.4))
    [running] = (await client.get("/evaluations")).json()
    assert (running["answered_count"], running["verdict"]) == (1, None)

    await store.save_answer(evaluation_id, build_answer("q2", recall=1.0))
    await store.finish(evaluation_id, "completed")
    [finished] = (await client.get("/evaluations")).json()
    assert (finished["answered_count"], finished["verdict"]) == (2, "review")
    assert finished["metrics"][3] == {
        "metric": "context_recall",
        "score": 0.7,
        "threshold": 0.75,
        "margin": -0.05,
    }


async def test_the_worst_answer_is_the_first(client, store):
    evaluation_id = await store.create(SETUP)
    for question_id, recall in [("q1", 1.0), ("q2", 0.3), ("q3", 0.0)]:
        await store.save_answer(evaluation_id, build_answer(question_id, recall))
    response = await client.get(f"/evaluations/{evaluation_id}/answers")
    assert [answer["question_id"] for answer in response.json()] == ["q3", "q2", "q1"]
    # The visitors do not need the errors, which can name the account of the model.
    assert "a detail of the server" not in response.text


async def test_an_unknown_evaluation_is_not_found(client):
    assert (await client.get("/evaluations/99/answers")).status_code == 404
