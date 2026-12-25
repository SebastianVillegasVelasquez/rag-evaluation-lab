"""Measures the retrieval. No language model takes part, so it is free."""

from collections.abc import Sequence
from dataclasses import dataclass

from rag_system.golden_set import Question
from rag_system.metrics import first_relevant_rank
from rag_system.retrieval import Retriever


@dataclass(frozen=True, slots=True)
class QuestionResult:
    question: Question
    search_rank: int | None
    rerank_rank: int | None


async def evaluate_retrieval(
    retriever: Retriever, questions: Sequence[Question]
) -> list[QuestionResult]:
    results = []
    for question in questions:
        found = await retriever.search(question.text)
        ranked = await retriever.rerank(question.text, found)
        reranked = [chunk for chunk, _ in ranked]
        results.append(
            QuestionResult(
                question,
                search_rank=first_relevant_rank(found, question.evidence),
                rerank_rank=first_relevant_rank(reranked, question.evidence),
            )
        )
    return results
