"""What the operator sees of a document before indexing it."""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import pairwise

import numpy as np

from rag_system.chunking import Chunk, Configuration
from rag_system.drafts import Draft
from rag_system.models import Embedder
from rag_system.repository import ChunkRepository

# Share of the chunks that two documents must have in common to be similar.
MIN_SIMILARITY = 0.3
MAX_SIMILAR_DOCUMENTS = 3


@dataclass(frozen=True, slots=True)
class SimilarDocument:
    document_id: str
    # Share of the chunks of the draft that this document already has.
    similarity: float


@dataclass(frozen=True, slots=True)
class PreviewedChunk:
    index: int
    text: str
    token_count: int
    # Characters at the start that are also at the end of the previous one.
    overlap: int
    # The embedding model does not read the end of the chunk.
    is_truncated: bool


@dataclass(frozen=True, slots=True)
class Preview:
    chunk_count: int
    average_tokens: int
    min_tokens: int
    max_tokens: int
    truncated_count: int
    chunks: list[PreviewedChunk]


@dataclass(frozen=True, slots=True)
class FoundChunk:
    index: int
    text: str
    # Cosine similarity, without reranking.
    score: float


async def find_similar_documents(
    chunks: Sequence[Chunk], repository: ChunkRepository
) -> list[SimilarDocument]:
    """Finds the indexed documents that repeat the text of a draft."""
    texts = {chunk.text for chunk in chunks}
    shared = await repository.count_shared_texts(
        texts, minimum=MIN_SIMILARITY * len(texts), limit=MAX_SIMILAR_DOCUMENTS
    )
    return [
        SimilarDocument(document_id, count / len(texts))
        for document_id, count in shared.items()
    ]


def preview(
    draft: Draft,
    configuration: Configuration,
    embedder: Embedder,
    offset: int,
    limit: int,
) -> Preview:
    """Shows how a configuration cuts the draft. Only some chunks are returned."""
    chunks = configuration.split(draft.document)
    tokens = embedder.count_tokens([chunk.text for chunk in chunks])
    overlaps = [0] + [
        min(max(0, previous.end - chunk.start), len(chunk.text))
        for previous, chunk in pairwise(chunks)
    ]
    previewed = [
        PreviewedChunk(
            index, chunk.text, count, overlap, is_truncated=count > embedder.max_tokens
        )
        for index, (chunk, count, overlap) in enumerate(
            zip(chunks, tokens, overlaps, strict=True)
        )
    ]
    return Preview(
        chunk_count=len(chunks),
        average_tokens=round(sum(tokens) / len(tokens)),
        min_tokens=min(tokens),
        max_tokens=max(tokens),
        truncated_count=sum(chunk.is_truncated for chunk in previewed),
        chunks=previewed[offset : offset + limit],
    )


def search(
    draft: Draft,
    configuration: Configuration,
    embedder: Embedder,
    question: str,
    limit: int,
) -> list[FoundChunk]:
    """Finds the closest chunks of the draft. Only the first search embeds them."""
    chunks = configuration.split(draft.document)
    embeddings = draft.load_embeddings(configuration.id)
    if embeddings is None:
        embeddings = embedder.embed_passages([chunk.text for chunk in chunks])
        draft.save_embeddings(configuration.id, embeddings)

    scores = embeddings @ embedder.embed_question(question)
    best = np.argsort(-scores, kind="stable")[:limit]
    return [FoundChunk(int(i), chunks[i].text, float(scores[i])) for i in best]
