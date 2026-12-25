import logging
import time
from collections.abc import AsyncIterator, Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from groq import AsyncGroq

from rag_system.events import (
    AnswerEvent,
    DoneEvent,
    ErrorEvent,
    Fragment,
    FragmentsEvent,
    NoAnswerEvent,
    TextEvent,
)
from rag_system.prompt import NO_ANSWER, build_messages
from rag_system.retrieval import RankedChunk, Retriever

logger = logging.getLogger(__name__)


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
    configuration_id: str
    on_finished: Callable[[QueryOutcome], None]

    async def answer(self, question: str) -> AsyncIterator[AnswerEvent]:
        started_at = time.perf_counter()
        chunk_count = None
        # It only changes if the query ends. When the visitor leaves, it does not.
        status = "cancelled"
        try:
            fragments = name_fragments(await find_chunks(self.retriever, question))
            chunk_count = len(fragments)
            yield FragmentsEvent(fragments=fragments)

            pieces = generate(self.llm, self.llm_model, question, fragments)
            async for event in read_answer(pieces):
                yield event

            status = "answered"
            yield DoneEvent(
                configuration_id=self.configuration_id,
                latency_ms=elapsed_ms(started_at),
            )
        except Exception:
            status = "failed"
            logger.exception("The question was not answered")
            yield ErrorEvent()
        finally:
            self.on_finished(QueryOutcome(status, elapsed_ms(started_at), chunk_count))


async def find_chunks(retriever: Retriever, question: str) -> list[RankedChunk]:
    return await retriever.rerank(question, await retriever.search(question))


def name_fragments(ranked: Sequence[RankedChunk]) -> list[Fragment]:
    """Gives each chunk the ID that the answer uses to cite it."""
    return [
        Fragment(
            id=f"f{position}",
            document_id=chunk.document_id,
            text=chunk.text,
            score=score,
        )
        for position, (chunk, score) in enumerate(ranked, start=1)
    ]


async def generate(
    llm: AsyncGroq, llm_model: str, question: str, fragments: Sequence[Fragment]
) -> AsyncIterator[str]:
    """Yields the text in pieces, as the language model writes it."""
    texts = {fragment.id: fragment.text for fragment in fragments}
    stream = await llm.chat.completions.create(
        model=llm_model, messages=build_messages(question, texts), stream=True
    )
    async for part in stream:
        if part.choices and part.choices[0].delta.content:
            yield part.choices[0].delta.content


async def read_answer(
    pieces: AsyncIterator[str],
) -> AsyncIterator[TextEvent | NoAnswerEvent]:
    """Tells an answer from the mark that means that there is none.

    The mark can arrive in several pieces, so the text waits while it may be one.
    """
    waiting = ""
    async for piece in pieces:
        waiting += piece
        if not NO_ANSWER.startswith(waiting.strip()):
            yield TextEvent(text=waiting)
            waiting = ""

    if waiting.strip() == NO_ANSWER:
        yield NoAnswerEvent()
    elif waiting:
        yield TextEvent(text=waiting)


def elapsed_ms(started_at: float) -> int:
    return round((time.perf_counter() - started_at) * 1000)
