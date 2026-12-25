"""An ingestion that keeps its progress, so it can be followed and retried."""

import asyncio
import logging
from collections.abc import Iterable
from dataclasses import dataclass, replace
from itertools import groupby

from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.chunking import CONFIGURATIONS
from rag_system.documents import Document, DocumentError, DocumentFolder
from rag_system.ingestion import index_document
from rag_system.job_documents import JobDocument, JobDocumentStore
from rag_system.job_store import Job, JobError, JobStatus
from rag_system.models import Embedder
from rag_system.repository import ChunkRepository

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class IngestionJobHandler:
    engine: AsyncEngine
    folder: DocumentFolder
    embedder: Embedder
    documents: JobDocumentStore

    async def run(self, job: Job) -> JobStatus:
        """Processes what is pending. A document that fails does not stop the rest.

        Raises:
            JobError: If the folder is empty.
        """
        if await self.documents.list_all(job.id):
            # It is a single document or a retry, which already have a plan.
            await self.documents.retry_failed(job.id)
        else:
            await self.documents.add(await self._plan(job))

        documents = await self.documents.list_all(job.id)
        pending = [document for document in documents if document.status == "pending"]
        for _, same_document in groupby(pending, key=lambda item: item.document_id):
            await self._process(same_document)

        counts = await self.documents.count([job.id])
        return "completed_with_errors" if counts[job.id].failed else "completed"

    async def _plan(self, job: Job) -> list[JobDocument]:
        """Lists what has to be done with every document."""
        supported, unsupported = await asyncio.to_thread(self.folder.list_ids)
        if not supported:
            # Otherwise, a wrong folder would look like one that was emptied.
            raise JobError("empty_folder", "The folder has no documents")

        plan = []
        for configuration_id in job.configuration_ids:
            repository = ChunkRepository(self.engine, configuration_id)
            missing = await repository.document_ids() - {*supported, *unsupported}
            plan += [JobDocument(job.id, id, configuration_id) for id in supported]
            plan += [
                JobDocument(
                    job.id,
                    id,
                    configuration_id,
                    status="skipped",
                    error_code="unsupported_format",
                )
                for id in unsupported
            ]
            plan += [
                JobDocument(
                    job.id,
                    id,
                    configuration_id,
                    status="pending" if job.delete_missing else "skipped",
                    change="deleted",
                )
                for id in missing
            ]
        return plan

    async def _process(self, same_document: Iterable[JobDocument]) -> None:
        """Processes a document in several configurations, reading it only once."""
        document = None
        for item in same_document:
            try:
                if item.change == "deleted":
                    result = await self._delete(item)
                else:
                    document = document or await asyncio.to_thread(
                        self.folder.read, item.document_id
                    )
                    result = await self._index(item, document)
            except DocumentError as error:
                result = replace(
                    item,
                    status="failed",
                    error_code=error.code,
                    error_message=str(error),
                )
            except Exception as error:
                logger.exception("%s was not indexed", item.document_id)
                result = replace(
                    item,
                    status="failed",
                    error_code="internal",
                    error_message=f"{type(error).__name__}: {error}"[:2000],
                )
            await self.documents.update(result)

    async def _index(self, item: JobDocument, document: Document) -> JobDocument:
        change, chunk_count = await index_document(
            document,
            CONFIGURATIONS[item.configuration_id],
            ChunkRepository(self.engine, item.configuration_id),
            self.embedder,
        )
        status = "unchanged" if change == "unchanged" else "indexed"
        return replace(item, status=status, change=change, chunk_count=chunk_count)

    async def _delete(self, item: JobDocument) -> JobDocument:
        repository = ChunkRepository(self.engine, item.configuration_id)
        await repository.delete_document(item.document_id)
        return replace(item, status="deleted", chunk_count=0)
