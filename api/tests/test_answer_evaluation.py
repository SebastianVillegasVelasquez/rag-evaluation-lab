import asyncio
from dataclasses import replace

import httpx
import pytest
from fakes import FakeLanguageModel, FakeRetriever
from groq import RateLimitError

from rag_system.answer_evaluation import AnswerEvaluator, clean_answer
from rag_system.evaluation_store import EvaluationStore, Setup
from rag_system.golden_set import Question
from rag_system.judge import Judgement

pytestmark = pytest.mark.integration

SETUP = Setup(
    configuration_id="recursive-256-20",
    golden_set_version="abc",
    question_count=2,
    llm_model="model",
    embedding_model="embedder",
    reranker_model="reranker",
    search_limit=5,
    rerank_limit=3,
    min_rerank_score=None,
    context_judge="llm",
)
QUESTIONS = [Question(id, f"{id}?", "A GIN index", evidence=()) for id in ("q1", "q2")]
GOOD = {
    "faithfulness": 1.0,
    "answer_relevancy": 0.9,
    "context_precision": 1.0,
    "context_recall": 1.0,
}
NO_QUOTA = RateLimitError(
    "no quota",
    response=httpx.Response(429, request=httpx.Request("POST", "http://x")),
    body=None,
)


class FakeJudge:
    """Gives the next judgement each time, or raises it if it is an exception."""

    def __init__(self, *judgements):
        self.judgements = list(judgements)
        self.questions = []

    async def score(self, question, answer, chunks):
        self.questions.append(question.id)
        self.answer = answer
        judgement = self.judgements.pop(0)
        if isinstance(judgement, BaseException):
            raise judgement
        return judgement


@pytest.fixture
def store(engine):
    return EvaluationStore(engine)


async def run(store, evaluation_id, judge):
    llm = FakeLanguageModel("Use GIN [f1].")
    evaluator = AnswerEvaluator(FakeRetriever("About GIN"), llm, "model", judge, store)
    return [answer async for answer in evaluator.run(evaluation_id, QUESTIONS)]


async def test_every_answer_is_scored_and_stored(store):
    evaluation_id = await store.create(SETUP)
    judge = FakeJudge(Judgement(GOOD, None), Judgement(GOOD, None))
    answers = await run(store, evaluation_id, judge)

    assert judge.answer == "Use GIN."
    assert await store.list_answers(evaluation_id) == answers
    assert await store.list_scores() == {evaluation_id: [GOOD, GOOD]}
    evaluation = await store.get(evaluation_id)
    assert evaluation.status == "completed"
    assert evaluation.finished_at is not None
    assert evaluation.setup == SETUP


async def test_only_what_is_missing_is_repeated(store):
    evaluation_id = await store.create(SETUP)
    partial = Judgement(GOOD | {"context_recall": None}, "context_recall: failed")
    await run(store, evaluation_id, FakeJudge(Judgement(GOOD, None), partial))
    assert (await store.get(evaluation_id)).status == "incomplete"

    judge = FakeJudge(Judgement(GOOD, None))
    await run(store, evaluation_id, judge)
    assert judge.questions == ["q2"]
    assert (await store.get(evaluation_id)).status == "completed"


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (NO_QUOTA, "llm_quota"),
        (RuntimeError("bug"), "internal"),
        (asyncio.CancelledError(), "interrupted"),
    ],
)
async def test_what_was_finished_is_kept_after_a_failure(store, error, reason):
    evaluation_id = await store.create(SETUP)
    with pytest.raises(type(error)):
        await run(store, evaluation_id, FakeJudge(Judgement(GOOD, None), error))

    evaluation = await store.get(evaluation_id)
    assert (evaluation.status, evaluation.failure_reason) == ("failed", reason)
    assert len(await store.list_answers(evaluation_id)) == 1


async def test_the_most_recent_evaluation_is_the_first(store):
    first = await store.create(SETUP)
    second = await store.create(replace(SETUP, question_count=1))
    assert [evaluation.id for evaluation in await store.list_all()] == [second, first]


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ("Use GIN [f1][f2]. Not BRIN. [f3]", "Use GIN. Not BRIN."),
        ("NO_ANSWER\n", "The documents do not contain the answer."),
    ],
)
def test_the_judge_reads_the_answer_without_marks(answer, expected):
    assert clean_answer(answer) == expected
