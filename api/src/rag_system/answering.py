import time
from collections.abc import AsyncIterator, Callable
from dataclasses import dataclass
from typing import Literal

from groq import AsyncGroq

from rag_system.prompt import build_messages
from rag_system.retrieval import Retriever


@dataclass(frozen=True, slots=True)
class QueryOutcome:
    """How a query went. It never includes the text of the question."""

    # Cancelled means that the visitor left before the end of the answer.
    status: Literal["answered", "failed", "cancelled"]
    latency_ms: int
    # None if the query ended before the chunks were found.
    chunk_count: int | None


@dataclass(frozen=True, slots=True)
class Answerer:
    """Answers questions with the chunks that the retriever finds."""

    retriever: Retriever
    llm: AsyncGroq
    llm_model: str
    on_finished: Callable[[QueryOutcome], None]

    async def answer(self, question: str) -> AsyncIterator[str]:
        """Yields the answer in pieces, as the language model writes it."""
        started_at = time.perf_counter()
        chunk_count = None
        # It only changes if the query ends. When the visitor leaves, it does not.
        status = "cancelled"
        try:
            found = await self.retriever.search(question)
            chunks = await self.retriever.rerank(question, found)
            chunk_count = len(chunks)

            stream = await self.llm.chat.completions.create(
                model=self.llm_model,
                messages=build_messages(question, [chunk.text for chunk in chunks]),
                stream=True,
            )
            async for event in stream:
                if event.choices and event.choices[0].delta.content:
                    yield event.choices[0].delta.content
            status = "answered"
        except Exception:
            status = "failed"
            raise
        finally:
            latency_ms = round((time.perf_counter() - started_at) * 1000)
            self.on_finished(QueryOutcome(status, latency_ms, chunk_count))
