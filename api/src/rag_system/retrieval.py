import asyncio
from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.chunking import Chunk
from rag_system.models import Embedder, Reranker
from rag_system.repository import ChunkRepository
from rag_system.settings import Settings


@dataclass(frozen=True, slots=True)
class Retriever:
    """Finds the chunks that help to answer a question, in two stages.

    The search is fast and looks at every chunk. The reranker is slow and precise,
    so it only looks at the few that the search returns.
    """

    repository: ChunkRepository
    embedder: Embedder
    reranker: Reranker
    search_limit: int
    rerank_limit: int
    min_rerank_score: float | None = None

    async def search(self, question: str) -> list[Chunk]:
        embedding = await asyncio.to_thread(self.embedder.embed_question, question)
        return await self.repository.search(embedding, self.search_limit)

    async def rerank(self, question: str, chunks: Sequence[Chunk]) -> list[Chunk]:
        """Keeps the most relevant chunks, the best one first."""
        if not chunks:
            return []
        texts = [chunk.text for chunk in chunks]
        scores = await asyncio.to_thread(self.reranker.score, question, texts)
        ranked = sorted(
            zip(scores, chunks, strict=True), key=lambda pair: pair[0], reverse=True
        )
        if self.min_rerank_score is not None:
            ranked = [pair for pair in ranked if pair[0] >= self.min_rerank_score]
        return [chunk for _, chunk in ranked[: self.rerank_limit]]


def build_retriever(
    engine: AsyncEngine, settings: Settings, configuration_id: str
) -> Retriever:
    """Loads the two models, which takes several seconds."""
    return Retriever(
        ChunkRepository(engine, configuration_id),
        Embedder(settings.embedding_model),
        Reranker(settings.reranker_model),
        settings.search_limit,
        settings.rerank_limit,
        settings.min_rerank_score,
    )
