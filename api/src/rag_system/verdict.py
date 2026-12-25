"""Decides whether the answers of a configuration are good enough."""

from collections.abc import Mapping
from typing import Literal

Metric = Literal[
    "faithfulness", "answer_relevancy", "context_precision", "context_recall"
]
Verdict = Literal["pass", "review", "fail"]

# From 0 to 1. None if the metric could not be measured.
type Scores = Mapping[Metric, float | None]

THRESHOLDS: dict[Metric, float] = {
    "faithfulness": 0.85,
    "answer_relevancy": 0.80,
    "context_precision": 0.75,
    "context_recall": 0.75,
}
# How far below its threshold a metric can be and still deserve a review.
TOLERANCE = 0.05


def margin(metric: Metric, score: float) -> float:
    """Distance to the threshold, negative when it is not reached."""
    # Without rounding, 0.80 - 0.85 is a bit less than -0.05.
    return round(score - THRESHOLDS[metric], 6)


def worst_margin(scores: Scores) -> float:
    """If no metric was measured, nothing is worse."""
    margins = [
        margin(metric, score) for metric, score in scores.items() if score is not None
    ]
    return min(margins, default=float("-inf"))


def decide(scores: Scores) -> Verdict | None:
    """None if a metric is missing."""
    if None in scores.values():
        return None
    worst = worst_margin(scores)
    if worst >= 0:
        return "pass"
    return "review" if worst >= -TOLERANCE else "fail"


def average(answers: list[Scores]) -> Scores:
    """Averages each metric over the answers where it was measured."""
    averages = {}
    for metric in THRESHOLDS:
        values = [scores[metric] for scores in answers if scores[metric] is not None]
        averages[metric] = sum(values) / len(values) if values else None
    return averages
