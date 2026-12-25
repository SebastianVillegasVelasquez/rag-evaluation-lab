"""Scores answers with RAGAS, where a language model acts as the judge.

The context can also be judged with positions, which spends no quota.
"""

import asyncio
import math
from collections.abc import Mapping, Sequence
from typing import NamedTuple, Protocol

from groq import AsyncGroq
from instructor import Mode, from_groq
from ragas.embeddings.base import BaseRagasEmbedding
from ragas.llms import InstructorLLM
from ragas.llms.base import InstructorModelArgs
from ragas.metrics.collections import (
    AnswerRelevancy,
    ContextPrecision,
    ContextRecall,
    Faithfulness,
)

from rag_system.chunking import Chunk
from rag_system.evaluation_store import ContextJudge
from rag_system.golden_set import Question
from rag_system.models import Embedder
from rag_system.range_judge import score_context
from rag_system.verdict import Metric, Scores


class Judgement(NamedTuple):
    scores: Scores
    # Why the missing scores are missing.
    error: str | None


class RagasMetric(Protocol):
    async def ascore(self, **arguments): ...


class RagasEmbedder(BaseRagasEmbedding):
    """Lets RAGAS use the embedding model of the search."""

    def __init__(self, embedder: Embedder) -> None:
        super().__init__()
        self._embedder = embedder

    def embed_text(self, text: str, **_) -> list[float]:
        # Answer relevancy only compares questions with questions.
        return self._embedder.embed_question(text).tolist()

    async def aembed_text(self, text: str, **_) -> list[float]:
        return await asyncio.to_thread(self.embed_text, text)


class Judge:
    def __init__(
        self, metrics: Mapping[Metric, RagasMetric], context_judge: ContextJudge
    ) -> None:
        self._metrics = metrics
        self._context_judge = context_judge

    async def score(
        self, question: Question, answer: str, chunks: Sequence[Chunk]
    ) -> Judgement:
        """Measures one metric at a time. If one fails, the others are kept."""
        response = {"response": answer}
        context = {"retrieved_contexts": [chunk.text for chunk in chunks]}
        reference = {"reference": question.reference}
        arguments = {
            "faithfulness": response | context,
            "answer_relevancy": response,
            "context_precision": reference | context,
            "context_recall": reference | context,
        }
        scores = {}
        errors = []
        for name, metric in self._metrics.items():
            scores[name] = None
            try:
                result = await metric.ascore(
                    user_input=question.text, **arguments[name]
                )
                if math.isnan(result.value):
                    raise ValueError("not a number")
                scores[name] = float(result.value)
            except Exception as error:
                errors.append(f"{name}: {type(error).__name__}: {error}")
        if self._context_judge == "ranges":
            scores |= score_context(chunks, question.evidence)
        return Judgement(scores, "\n".join(errors) or None)


def build_judge(
    client: AsyncGroq, model: str, embedder: Embedder, context_judge: ContextJudge
) -> Judge:
    llm = InstructorLLM(
        client=from_groq(client, mode=Mode.JSON_SCHEMA),
        model=model,
        provider="groq",
        model_args=InstructorModelArgs(max_tokens=4096),
        reasoning_effort="low",
    )
    metrics = {
        "faithfulness": Faithfulness(llm=llm),
        "answer_relevancy": AnswerRelevancy(
            llm=llm, embeddings=RagasEmbedder(embedder)
        ),
    }
    if context_judge == "llm":
        metrics["context_precision"] = ContextPrecision(llm=llm)
        metrics["context_recall"] = ContextRecall(llm=llm)
    return Judge(metrics, context_judge)
