"""Measures the retrieval. No language model takes part, so it is free and fast."""

from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from rag_system.golden_set import Evidence, Question
from rag_system.retrieval import Retriever
from rag_system.store import FoundChunk

# Part of the evidence that a chunk must contain to be relevant.
MIN_COVERAGE = 0.5


def is_relevant(chunk: FoundChunk, evidence: Evidence) -> bool:
    if chunk.document != evidence.document:
        return False
    shared = min(chunk.end, evidence.end) - max(chunk.start, evidence.start)
    return shared >= MIN_COVERAGE * (evidence.end - evidence.start)


def first_relevant(chunks: Sequence[FoundChunk], question: Question) -> int | None:
    """Position of the first chunk relevant to any evidence, counting from 1."""
    for position, chunk in enumerate(chunks, start=1):
        if any(is_relevant(chunk, evidence) for evidence in question.evidence):
            return position
    return None


@dataclass(frozen=True, slots=True)
class Ranking:
    """Where the first relevant chunk of each question was."""

    positions: tuple[int | None, ...]

    def hit_at(self, k: int) -> float:
        hits = sum(p is not None and p <= k for p in self.positions)
        return hits / len(self.positions)

    @property
    def mrr(self) -> float:
        return sum(1 / p for p in self.positions if p) / len(self.positions)


@dataclass(frozen=True, slots=True)
class RetrievalReport:
    configuration: str
    searched: Ranking
    reranked: Ranking
    # Best score of the reranker for each question, by whether it has an answer.
    answerable_scores: tuple[float, ...]
    unanswerable_scores: tuple[float, ...]
    # Questions whose evidence was not among the chunks kept.
    missed: tuple[str, ...]


def evaluate_retrieval(
    retriever: Retriever, configuration: str, questions: Iterable[Question], kept: int
) -> RetrievalReport:
    searched, reranked, answerable, unanswerable, missed = [], [], [], [], []
    for question in questions:
        candidates = retriever.search(configuration, question.text)
        if not candidates:
            raise LookupError(f"{configuration} is not indexed")
        chunks = retriever.rerank(question.text, candidates)
        if not question.evidence:
            unanswerable.append(chunks[0].score)
            continue
        answerable.append(chunks[0].score)
        searched.append(first_relevant(candidates, question))
        position = first_relevant(chunks, question)
        reranked.append(position)
        if position is None or position > kept:
            missed.append(question.id)
    return RetrievalReport(
        configuration,
        Ranking(tuple(searched)),
        Ranking(tuple(reranked)),
        tuple(answerable),
        tuple(unanswerable),
        tuple(missed),
    )
