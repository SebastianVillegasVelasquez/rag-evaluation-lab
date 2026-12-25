"""Scores answers with RAGAS, where a language model acts as the judge."""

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

from rag_system.models import Embedder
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
    def __init__(self, metrics: Mapping[Metric, RagasMetric]) -> None:
        self._metrics = metrics

    async def score(
        self, question: str, answer: str, contexts: Sequence[str], reference: str
    ) -> Judgement:
        """Measures one metric at a time. If one fails, the others are kept."""
        response = {"response": answer}
        context = {"retrieved_contexts": list(contexts)}
        arguments = {
            "faithfulness": response | context,
            "answer_relevancy": response,
            "context_precision": {"reference": reference} | context,
            "context_recall": {"reference": reference} | context,
        }
        scores = {}
        errors = []
        for name, metric in self._metrics.items():
            scores[name] = None
            try:
                result = await metric.ascore(user_input=question, **arguments[name])
                if math.isnan(result.value):
                    raise ValueError("not a number")
                scores[name] = float(result.value)
            except Exception as error:
                errors.append(f"{name}: {type(error).__name__}: {error}")
        return Judgement(scores, "\n".join(errors) or None)


def build_judge(client: AsyncGroq, model: str, embedder: Embedder) -> Judge:
    llm = InstructorLLM(
        client=from_groq(client, mode=Mode.JSON_SCHEMA),
        model=model,
        provider="groq",
        model_args=InstructorModelArgs(max_tokens=4096),
        reasoning_effort="low",
    )
    return Judge(
        {
            "faithfulness": Faithfulness(llm=llm),
            "answer_relevancy": AnswerRelevancy(
                llm=llm, embeddings=RagasEmbedder(embedder)
            ),
            "context_precision": ContextPrecision(llm=llm),
            "context_recall": ContextRecall(llm=llm),
        }
    )
