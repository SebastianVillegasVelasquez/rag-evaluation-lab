from dataclasses import dataclass, replace

from rag_system.models import Embedder, Reranker
from rag_system.store import FoundChunk, Store


@dataclass(frozen=True, slots=True)
class Retriever:
    """Finds the chunks that help to answer a question, in two stages.

    The search compares vectors made separately: fast, but approximate. The
    reranker reads the question and each candidate together: slow, but better.
    """

    store: Store
    embedder: Embedder
    reranker: Reranker
    candidates: int

    def search(self, configuration: str, question: str) -> list[FoundChunk]:
        embedding = self.embedder.question(question)
        return self.store.search(configuration, embedding, self.candidates)

    def rerank(self, question: str, chunks: list[FoundChunk]) -> list[FoundChunk]:
        scores = self.reranker.scores(question, [chunk.text for chunk in chunks])
        scored = [
            replace(chunk, score=score)
            for chunk, score in zip(chunks, scores, strict=True)
        ]
        return sorted(scored, key=lambda chunk: chunk.score, reverse=True)
