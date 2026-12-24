import pytest

from rag_system.chunking import Chunk
from rag_system.golden_set import Evidence
from rag_system.metrics import (
    first_relevant_rank,
    hit_at_k,
    is_relevant,
    mean_reciprocal_rank,
)

EVIDENCE = Evidence("a.md", 100, 200)


def chunk(start, end, document_id="a.md"):
    return Chunk(document_id, start, "x" * (end - start))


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


def test_the_rank_is_the_position_of_the_first_relevant_chunk():
    irrelevant, relevant = chunk(0, 50), chunk(100, 200)
    assert first_relevant_rank([irrelevant, relevant, relevant], [EVIDENCE]) == 2
    assert first_relevant_rank([irrelevant], [EVIDENCE]) is None


def test_the_averages_count_the_questions_without_a_hit():
    ranks = [1, 2, 4, None]
    assert hit_at_k(ranks, 1) == 0.25
    assert hit_at_k(ranks, 3) == 0.5
    assert mean_reciprocal_rank(ranks) == pytest.approx((1 + 1 / 2 + 1 / 4) / 4)
