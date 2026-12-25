from types import SimpleNamespace

from rag_system.chunking import Chunk
from rag_system.golden_set import Evidence, Question
from rag_system.judge import Judge

QUESTION = Question("q", "Which?", "A GIN index", (Evidence("a.md", 0, 9),))
CHUNKS = [Chunk("a.md", 0, "About GIN")]


class FakeMetric:
    def __init__(self, value):
        self.value = value

    async def ascore(self, **arguments):
        self.arguments = arguments
        if isinstance(self.value, Exception):
            raise self.value
        return SimpleNamespace(value=self.value)


async def test_a_metric_that_fails_does_not_spoil_the_others():
    faithfulness = FakeMetric(0.5)
    judge = Judge(
        {
            "faithfulness": faithfulness,
            "answer_relevancy": FakeMetric(float("nan")),
            "context_recall": FakeMetric(TimeoutError("too slow")),
        },
        "llm",
    )
    scores, error = await judge.score(QUESTION, "GIN", CHUNKS)

    assert scores == {
        "faithfulness": 0.5,
        "answer_relevancy": None,
        "context_recall": None,
    }
    assert error.splitlines() == [
        "answer_relevancy: ValueError: not a number",
        "context_recall: TimeoutError: too slow",
    ]
    assert faithfulness.arguments == {
        "user_input": "Which?",
        "response": "GIN",
        "retrieved_contexts": ["About GIN"],
    }


async def test_the_ranges_score_the_context_without_the_language_model():
    answer_metrics = {
        "faithfulness": FakeMetric(0.5),
        "answer_relevancy": FakeMetric(0.7),
    }
    scores, error = await Judge(answer_metrics, "ranges").score(QUESTION, "GIN", CHUNKS)
    assert scores == {
        "faithfulness": 0.5,
        "answer_relevancy": 0.7,
        "context_precision": 1,
        "context_recall": 1,
    }
    assert error is None
