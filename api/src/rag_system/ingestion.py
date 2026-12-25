import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field
from typing import Literal

from rag_system.chunking import Chunk, Configuration
from rag_system.documents import Document
from rag_system.models import Embedder
from rag_system.repository import ChunkRepository

Change = Literal["new", "modified", "unchanged"]


@dataclass(slots=True)
class IngestionReport:
    """The documents of the folder by what was done, and those no longer in it."""

    new: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


async def detect_change(
    document_id: str,
    chunks: list[Chunk],
    repository: ChunkRepository,
    embedding_model: str,
) -> Change:
    """Compares the chunks of a document with those in the index."""
    if chunks == await repository.load_chunks(document_id, embedding_model):
        return "unchanged"
    return "modified" if await repository.has_document(document_id) else "new"


async def index_document(
    document: Document,
    configuration: Configuration,
    repository: ChunkRepository,
    embedder: Embedder,
) -> tuple[Change, int]:
    """Brings one document up to date. It is embedded only if it changed.

    Returns:
        What changed, and how many chunks the document has.
    """
    chunks = await asyncio.to_thread(configuration.split, document)
    change = await detect_change(document.id, chunks, repository, embedder.name)
    if change == "unchanged":
        return change, len(chunks)

    texts = [chunk.text for chunk in chunks]
    embeddings = await asyncio.to_thread(embedder.embed_passages, texts)
    await repository.replace_document(document.id, chunks, embeddings, embedder.name)
    return change, len(chunks)


async def ingest_documents(
    documents: Sequence[Document],
    configuration: Configuration,
    repository: ChunkRepository,
    embedder: Embedder,
    delete_missing: bool = False,
) -> IngestionReport:
    """Brings the index up to date with all the documents of the folder."""
    report = IngestionReport()
    for document in documents:
        change, _ = await index_document(document, configuration, repository, embedder)
        getattr(report, change).append(document.id)

    folder_ids = {document.id for document in documents}
    report.missing = sorted(await repository.document_ids() - folder_ids)
    if delete_missing:
        for document_id in report.missing:
            await repository.delete_document(document_id)
    return report
