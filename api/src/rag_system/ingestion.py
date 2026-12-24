import asyncio
from collections.abc import Sequence
from dataclasses import dataclass, field

from rag_system.chunking import Configuration
from rag_system.documents import Document
from rag_system.models import Embedder
from rag_system.repository import ChunkRepository


@dataclass(slots=True)
class IngestionReport:
    """The documents of the folder by what was done, and those no longer in it."""

    new: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    missing: list[str] = field(default_factory=list)


async def ingest_documents(
    documents: Sequence[Document],
    configuration: Configuration,
    repository: ChunkRepository,
    embedder: Embedder,
    delete_missing: bool = False,
) -> IngestionReport:
    """Brings the index up to date. Only new or modified documents are embedded."""
    report = IngestionReport()
    indexed_ids = await repository.document_ids()

    for document in documents:
        chunks = configuration.split(document)
        if chunks == await repository.load_chunks(document.id, embedder.name):
            report.unchanged.append(document.id)
            continue

        texts = [chunk.text for chunk in chunks]
        embeddings = await asyncio.to_thread(embedder.embed_passages, texts)
        await repository.replace_document(
            document.id, chunks, embeddings, embedder.name
        )
        if document.id in indexed_ids:
            report.modified.append(document.id)
        else:
            report.new.append(document.id)

    report.missing = sorted(indexed_ids - {document.id for document in documents})
    if delete_missing:
        for document_id in report.missing:
            await repository.delete_document(document_id)
    return report
