import pytest

from rag_system.verdict import average, decide, worst_margin


def scores(faithfulness=0.9, relevancy=0.9, precision=0.9, recall=0.9):
    return {
        "faithfulness": faithfulness,
        "answer_relevancy": relevancy,
        "context_precision": precision,
        "context_recall": recall,
    }


@pytest.mark.parametrize(
    ("measured", "verdict"),
    [
        (scores(0.85, 0.80, 0.75, 0.75), "pass"),
        (scores(faithfulness=0.80), "review"),
        (scores(recall=0.70), "review"),
        (scores(recall=0.69), "fail"),
        (scores(relevancy=0.78, recall=0.2), "fail"),
        (scores(recall=None), None),
    ],
)
def test_the_worst_metric_decides(measured, verdict):
    assert decide(measured) == verdict


def test_an_average_ignores_what_was_not_measured():
    averages = average([scores(recall=None), scores(recall=0.5), scores(recall=0.7)])
    assert averages["context_recall"] == pytest.approx(0.6)
    assert average([])["context_recall"] is None


def test_an_answer_without_scores_is_the_worst():
    unknown = scores(None, None, None, None)
    assert worst_margin(unknown) < worst_margin(scores(0, 0, 0, 0))
