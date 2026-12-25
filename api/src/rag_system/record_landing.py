"""Records the results that the landing page shows, so it works without the API.

It needs every configuration indexed and one evaluation of the answers. It calls no
language model. Run it with: uv run python -m rag_system.record_landing
"""

import asyncio
import json
from collections.abc import Sequence
from dataclasses import replace
from datetime import UTC, datetime

from sqlalchemy.ext.asyncio import create_async_engine

from rag_system.chunking import CONFIGURATIONS, PRODUCTION, Configuration
from rag_system.documents import load_documents
from rag_system.evaluation_store import EvaluationStore
from rag_system.golden_set import Question, load_golden_set
from rag_system.metrics import hit_at_k, mean_reciprocal_rank
from rag_system.repository import ChunkRepository
from rag_system.retrieval import Retriever, build_retriever
from rag_system.retrieval_evaluation import QuestionResult, evaluate_retrieval
from rag_system.settings import ROOT, Settings

RECORDED = ROOT / "web" / "src" / "landing" / "recorded.json"
# The one whose path is shown step by step.
JOURNEY_QUESTION = "hash-index-range"
# Only the first numbers of the vector are drawn.
SHOWN_DIMENSIONS = 48


async def record() -> dict:
    settings = Settings()
    engine = create_async_engine(settings.database_url)
    questions = load_golden_set(
        settings.golden_set, load_documents(settings.corpus_dir)
    )
    production = build_retriever(engine, settings, PRODUCTION.id)

    results = []
    for configuration in CONFIGURATIONS.values():
        retriever = replace(
            production, repository=ChunkRepository(engine, configuration.id)
        )
        measured = await evaluate_retrieval(retriever, questions)
        results.append(describe_result(configuration, measured, settings.rerank_limit))
        print(f"Measured {configuration.id}")

    [question] = [item for item in questions if item.id == JOURNEY_QUESTION]
    journey = await describe_journey(production, question, EvaluationStore(engine))
    await engine.dispose()
    return {
        "recorded_on": datetime.now(UTC).date().isoformat(),
        "question_count": len(questions),
        "results": results,
        "journey": journey,
    }


def describe_result(
    configuration: Configuration, measured: Sequence[QuestionResult], kept: int
) -> dict:
    search_ranks = [result.search_rank for result in measured]
    rerank_ranks = [result.rerank_rank for result in measured]
    return {
        "id": configuration.id,
        "size": configuration.size,
        "overlap": configuration.overlap,
        "is_production": configuration is PRODUCTION,
        "first_after_search": hit_at_k(search_ranks, 1),
        "first_after_rerank": hit_at_k(rerank_ranks, 1),
        "kept_after_rerank": hit_at_k(rerank_ranks, kept),
        "mrr_after_rerank": mean_reciprocal_rank(rerank_ranks),
    }


async def describe_journey(
    retriever: Retriever, question: Question, store: EvaluationStore
) -> dict:
    """Follows a question from its vector to its answer."""
    embedding = retriever.embedder.embed_question(question.text)
    found = await retriever.search(question.text)
    texts = [chunk.text for chunk in found]
    similarities = retriever.embedder.embed_passages(texts) @ embedding
    scores = retriever.reranker.score(question.text, texts)
    kept = [chunk for chunk, _ in await retriever.rerank(question.text, found)]
    return {
        "question": question.text,
        "embedding": [round(float(n), 4) for n in embedding[:SHOWN_DIMENSIONS]],
        "dimensions": len(embedding),
        "fragments": [
            {
                "document_id": chunk.document_id,
                "text": chunk.text,
                "similarity": round(float(similarity), 3),
                "score": round(float(score), 3),
                "rank": kept.index(chunk) + 1 if chunk in kept else None,
            }
            for chunk, similarity, score in zip(
                found, similarities, scores, strict=True
            )
        ],
        "answer": await find_answer(store, question.id),
    }


async def find_answer(store: EvaluationStore, question_id: str) -> str:
    """The most recent one that an evaluation of production stored."""
    for evaluation in await store.list_all():
        if evaluation.setup.configuration_id == PRODUCTION.id:
            for answer in await store.list_answers(evaluation.id):
                if answer.question_id == question_id:
                    return answer.answer
    raise LookupError(f"No evaluation of production has answered {question_id}")


if __name__ == "__main__":
    recorded = asyncio.run(record())
    RECORDED.write_text(
        json.dumps(recorded, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
        newline="\n",
    )
