"""Scores the context with positions, without a language model.

A chunk is a range of its document: where it starts and how long it is. The evidence
of a question is another one, so it is enough to compare them.
"""

from collections.abc import Sequence

from rag_system.chunking import Chunk
from rag_system.golden_set import Evidence
from rag_system.metrics import is_relevant
from rag_system.verdict import Scores


def score_context(chunks: Sequence[Chunk], evidence: Sequence[Evidence]) -> Scores:
    return {
        "context_precision": measure_precision(chunks, evidence),
        "context_recall": measure_recall(chunks, evidence),
    }


def measure_precision(chunks: Sequence[Chunk], evidence: Sequence[Evidence]) -> float:
    """1 if the relevant chunks are the first ones. RAGAS uses the same formula."""
    relevant_count = 0
    total = 0.0
    for position, chunk in enumerate(chunks, start=1):
        if any(is_relevant(chunk, item) for item in evidence):
            relevant_count += 1
            total += relevant_count / position
    return total / relevant_count if relevant_count else 0.0


def measure_recall(chunks: Sequence[Chunk], evidence: Sequence[Evidence]) -> float:
    """Part of the evidence that is in the chunks.

    Any evidence is enough to answer, so the one that is covered best counts.
    """
    return max((measure_coverage(chunks, item) for item in evidence), default=0.0)


def measure_coverage(chunks: Sequence[Chunk], evidence: Evidence) -> float:
    """Two chunks can share some text, which only counts once."""
    covered = set()
    for chunk in chunks:
        if chunk.document_id == evidence.document_id:
            start = max(chunk.start, evidence.start)
            end = min(chunk.end, evidence.end)
            covered.update(range(start, end))
    return len(covered) / (evidence.end - evidence.start)
