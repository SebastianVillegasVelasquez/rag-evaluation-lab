from types import SimpleNamespace

from rag_system.judge import Judge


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
        }
    )
    scores, error = await judge.score("Which?", "GIN", ["About GIN"], "A GIN index")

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
