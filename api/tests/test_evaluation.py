import pytest

from rag_system.evaluation import Ranking, evaluate_retrieval, is_relevant
from rag_system.golden_set import Evidence, Question
from rag_system.store import FoundChunk

EVIDENCE = Evidence("a.md", 100, 200)


def chunk(start, end, document="a.md", score=0.0):
    return FoundChunk(document, start, end, "", score)


@pytest.mark.parametrize(
    ("found", "expected"),
    [
        (chunk(0, 300), True),
        (chunk(150, 300), True),
        (chunk(151, 300), False),
        (chunk(120, 160), False),
        (chunk(0, 100), False),
        (chunk(0, 300, "b.md"), False),
    ],
)
def test_a_relevant_chunk_has_half_of_the_evidence(found, expected):
    assert is_relevant(found, EVIDENCE) is expected


def test_the_metrics_of_a_ranking():
    ranking = Ranking((1, 2, 4, None))
    assert ranking.hit_at(3) == 0.5
    assert ranking.mrr == pytest.approx((1 + 1 / 2 + 1 / 4) / 4)


class FakeRetriever:
    """Finds the answer second, and the reranker moves it to the first place."""

    def __init__(self, found):
        self.found = found

    def search(self, configuration, question):
        return self.found

    def rerank(self, question, chunks):
        return sorted(chunks, key=lambda item: item.score, reverse=True)


def test_unanswerable_questions_do_not_enter_the_averages():
    retriever = FakeRetriever([chunk(0, 50, score=1), chunk(100, 200, score=5)])
    questions = [
        Question("known", "?", "r", (EVIDENCE,)),
        Question("elsewhere", "?", "r", (Evidence("b.md", 0, 9),)),
        Question("none", "?", None, ()),
    ]
    report = evaluate_retrieval(retriever, "c", questions, kept=3)
    assert report.searched.positions == (2, None)
    assert report.reranked.positions == (1, None)
    assert report.missed == ("elsewhere",)
    assert report.answerable_scores == (5, 5)
    assert report.unanswerable_scores == (5,)


def test_a_configuration_without_chunks_is_an_error_and_not_a_zero():
    question = Question("q", "?", "r", (EVIDENCE,))
    with pytest.raises(LookupError):
        evaluate_retrieval(FakeRetriever([]), "c", [question], kept=3)
