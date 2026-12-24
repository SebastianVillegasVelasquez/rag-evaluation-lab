"""How good a ranking is. A rank is the position of the first relevant chunk."""

from collections.abc import Sequence

from rag_system.chunking import Chunk
from rag_system.golden_set import Evidence

# Part of the evidence that a chunk must contain to be relevant.
MIN_COVERAGE = 0.5


def is_relevant(chunk: Chunk, evidence: Evidence) -> bool:
    if chunk.document_id != evidence.document_id:
        return False
    shared = min(chunk.end, evidence.end) - max(chunk.start, evidence.start)
    return shared >= MIN_COVERAGE * (evidence.end - evidence.start)


def first_relevant_rank(
    chunks: Sequence[Chunk], evidence: Sequence[Evidence]
) -> int | None:
    """Counts from 1. None if no chunk is relevant."""
    for rank, chunk in enumerate(chunks, start=1):
        if any(is_relevant(chunk, item) for item in evidence):
            return rank
    return None


def hit_at_k(ranks: Sequence[int | None], k: int) -> float:
    """Share of questions with a relevant chunk among the first k."""
    hits = [rank for rank in ranks if rank is not None and rank <= k]
    return len(hits) / len(ranks)


def mean_reciprocal_rank(ranks: Sequence[int | None]) -> float:
    """1 if the relevant chunk is always the first, and lower the further it is."""
    return sum(1 / rank for rank in ranks if rank is not None) / len(ranks)
