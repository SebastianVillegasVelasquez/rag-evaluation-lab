from types import SimpleNamespace

import pytest

from rag_system.chunking import PRODUCTION
from rag_system.record_landing import describe_result, find_answer
from rag_system.retrieval_evaluation import QuestionResult


def test_the_shares_count_what_reaches_the_model():
    ranks = [(1, 1), (4, 2), (5, None), (None, None)]
    measured = [QuestionResult(None, search, rerank) for search, rerank in ranks]
    result = describe_result(PRODUCTION, measured, kept=3)
    assert result["is_production"]
    assert result["first_after_search"] == 0.25
    assert result["first_after_rerank"] == 0.25
    assert result["kept_after_rerank"] == 0.5


class FakeStore:
    """Has an evaluation of each configuration, the most recent one first."""

    def __init__(self, *configuration_ids):
        self.configuration_ids = configuration_ids

    async def list_all(self):
        return [
            SimpleNamespace(id=id, setup=SimpleNamespace(configuration_id=id))
            for id in self.configuration_ids
        ]

    async def list_answers(self, evaluation_id):
        return [SimpleNamespace(question_id="q", answer=f"Answer of {evaluation_id}")]


async def test_the_answer_is_the_one_of_production():
    store = FakeStore("simple-512-50", PRODUCTION.id)
    assert await find_answer(store, "q") == f"Answer of {PRODUCTION.id}"


async def test_without_an_answer_nothing_is_recorded():
    with pytest.raises(LookupError):
        await find_answer(FakeStore(PRODUCTION.id), "another")
