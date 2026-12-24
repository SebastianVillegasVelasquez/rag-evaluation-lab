import hashlib
from collections.abc import Iterable
from dataclasses import dataclass, field

from rag_system.chunking import Chunk, Configuration
from rag_system.documents import Document
from rag_system.models import Embedder
from rag_system.store import Store


@dataclass(slots=True)
class IndexReport:
    new: list[str] = field(default_factory=list)
    modified: list[str] = field(default_factory=list)
    unchanged: list[str] = field(default_factory=list)
    # Indexed, but no longer in the folder.
    missing: list[str] = field(default_factory=list)


def fingerprint(chunks: Iterable[Chunk], model: str) -> str:
    """Identifies the chunks of a document and the model that embeds them."""
    digest = hashlib.sha256(model.encode())
    for chunk in chunks:
        digest.update(f"\0{chunk.start}\0{chunk.text}".encode())
    return digest.hexdigest()


def index_documents(
    documents: Iterable[Document],
    configuration: Configuration,
    store: Store,
    embedder: Embedder,
    delete_missing: bool = False,
) -> IndexReport:
    """Indexes the new and modified documents, and leaves the others alone."""
    report = IndexReport()
    indexed = store.fingerprints(configuration.id)
    for document in documents:
        previous = indexed.pop(document.id, None)
        chunks = configuration.chunk(document.text)
        current = fingerprint(chunks, embedder.name)
        if previous == current:
            report.unchanged.append(document.id)
            continue
        embeddings = embedder.passages([chunk.text for chunk in chunks])
        store.replace_document(
            configuration.id, document.id, current, chunks, embeddings
        )
        (report.new if previous is None else report.modified).append(document.id)

    report.missing = sorted(indexed)
    if delete_missing:
        for document_id in report.missing:
            store.delete_document(configuration.id, document_id)
    return report
