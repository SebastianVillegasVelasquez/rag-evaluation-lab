import pytest

from rag_system.chunking import Chunk
from rag_system.golden_set import Evidence
from rag_system.range_judge import measure_precision, measure_recall

EVIDENCE = Evidence("a.md", 100, 200)


def chunk(start, end, document_id="a.md"):
    return Chunk(document_id, start, "x" * (end - start))


HIT, MISS = chunk(50, 250), chunk(300, 400)


@pytest.mark.parametrize(
    ("chunks", "expected"),
    [
        ([HIT, MISS, MISS], 1),
        ([MISS, HIT, MISS], 1 / 2),
        ([HIT, MISS, HIT], (1 + 2 / 3) / 2),
        ([MISS], 0),
        ([], 0),
    ],
)
def test_the_precision_is_higher_when_the_relevant_chunks_are_first(chunks, expected):
    assert measure_precision(chunks, [EVIDENCE]) == pytest.approx(expected)


@pytest.mark.parametrize(
    ("chunks", "expected"),
    [
        ([HIT], 1),
        ([chunk(0, 130)], 0.3),
        ([chunk(0, 130), chunk(180, 300)], 0.5),
        # The characters from 120 to 130 are in both.
        ([chunk(0, 130), chunk(120, 150)], 0.5),
        ([chunk(100, 200, "b.md")], 0),
        ([], 0),
    ],
)
def test_the_recall_is_the_part_of_the_evidence_in_the_chunks(chunks, expected):
    assert measure_recall(chunks, [EVIDENCE]) == expected


def test_one_evidence_is_enough():
    other = Evidence("b.md", 0, 100)
    assert measure_recall([HIT], [other, EVIDENCE]) == 1
