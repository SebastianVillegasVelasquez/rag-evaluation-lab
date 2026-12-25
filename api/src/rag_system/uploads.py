"""The part of the API to try a document and, if it is good, index it."""

import asyncio
from datetime import datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, Request, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system import draft_review
from rag_system.chunking import CONFIGURATIONS, PRODUCTION, Configuration
from rag_system.documents import DocumentError, DocumentFolder
from rag_system.draft_review import FoundChunk, Preview, SimilarDocument
from rag_system.drafts import Draft, DraftStore, is_valid_filename
from rag_system.job_documents import JobDocument, insert_documents
from rag_system.job_store import Job, insert_job
from rag_system.models import Embedder
from rag_system.operation import (
    ConfigurationIds,
    Documents,
    Folder,
    JobResponse,
    Jobs,
    describe_job,
)
from rag_system.operator_key import require_operator
from rag_system.repository import ChunkRepository

MAX_BYTES = 20 * 1024 * 1024

router = APIRouter(
    prefix="/api/v1/uploads",
    dependencies=[Depends(require_operator)],
    responses={401: {"description": "The operator key is missing or wrong"}},
)


class DraftResponse(BaseModel):
    id: UUID
    filename: str
    document_id: str
    character_count: int
    replaces_existing: bool
    similar_documents: list[SimilarDocument]
    expires_at: datetime


class SearchRequest(BaseModel):
    configuration_id: str
    question: str = Field(max_length=1000, pattern=r"\S")
    limit: int = Field(default=3, ge=1, le=10)


class IndexRequest(BaseModel):
    configuration_ids: ConfigurationIds
    replace: bool = Field(
        default=False, description="Confirms that a document is replaced."
    )


def get_engine(request: Request) -> AsyncEngine:
    return request.app.state.engine


def get_embedder(request: Request) -> Embedder:
    return request.app.state.embedder


def get_drafts(request: Request) -> DraftStore:
    return request.app.state.drafts


Engine = Annotated[AsyncEngine, Depends(get_engine)]
LoadedEmbedder = Annotated[Embedder, Depends(get_embedder)]
Drafts = Annotated[DraftStore, Depends(get_drafts)]


async def get_draft(draft_id: UUID, drafts: Drafts) -> Draft:
    draft = await asyncio.to_thread(drafts.get, draft_id)
    if draft is None:
        raise HTTPException(404, "The draft does not exist or has expired")
    return draft


def get_configuration(configuration_id: str) -> Configuration:
    if configuration_id not in CONFIGURATIONS:
        raise HTTPException(422, f"Unknown configuration: {configuration_id}")
    return CONFIGURATIONS[configuration_id]


ExistingDraft = Annotated[Draft, Depends(get_draft)]


@router.post("", status_code=201)
async def upload(
    file: UploadFile, drafts: Drafts, folder: Folder, engine: Engine
) -> DraftResponse:
    """Reads a document without indexing it."""
    filename = file.filename or ""
    if not is_valid_filename(filename):
        raise HTTPException(422, "The name of the file is not valid")
    content = await file.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise HTTPException(413, "The file is larger than 20 MB")
    try:
        draft = await asyncio.to_thread(drafts.create, filename, content)
    except DocumentError as error:
        status = 415 if error.code == "unsupported_format" else 422
        raise HTTPException(status, str(error)) from error

    document = draft.document
    chunks = await asyncio.to_thread(PRODUCTION.split, document)
    return DraftResponse(
        id=draft.id,
        filename=filename,
        document_id=document.id,
        character_count=len(document.text),
        replaces_existing=(folder.path / document.id).is_file(),
        similar_documents=await draft_review.find_similar_documents(
            chunks, ChunkRepository(engine, PRODUCTION.id)
        ),
        expires_at=draft.expires_at,
    )


@router.get("/{draft_id}/chunks")
async def preview_chunks(
    draft: ExistingDraft,
    configuration: Annotated[Configuration, Depends(get_configuration)],
    embedder: LoadedEmbedder,
    offset: Annotated[int, Query(ge=0)] = 0,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> Preview:
    """Shows how a configuration cuts the document."""
    return await asyncio.to_thread(
        draft_review.preview, draft, configuration, embedder, offset, limit
    )


@router.post("/{draft_id}/search")
async def search_draft(
    draft: ExistingDraft, body: SearchRequest, embedder: LoadedEmbedder
) -> list[FoundChunk]:
    """Searches only in this document."""
    configuration = get_configuration(body.configuration_id)
    return await asyncio.to_thread(
        draft_review.search, draft, configuration, embedder, body.question, body.limit
    )


@router.post("/{draft_id}/index", status_code=202)
async def index_draft(
    draft: ExistingDraft,
    body: IndexRequest,
    drafts: Drafts,
    folder: Folder,
    engine: Engine,
    jobs: Jobs,
    documents: Documents,
) -> JobResponse:
    """Adds the document to the folder, and indexes it in the background."""
    document_id = draft.document.id
    if (folder.path / document_id).exists() and not body.replace:
        raise HTTPException(409, f"{document_id} already exists")
    job = await publish_and_queue(draft, folder, body.configuration_ids, engine)
    await asyncio.to_thread(drafts.discard, draft)
    return await describe_job(job.id, jobs, documents)


@router.delete("/{draft_id}", status_code=204)
async def discard_draft(draft: ExistingDraft, drafts: Drafts) -> None:
    await asyncio.to_thread(drafts.discard, draft)


async def publish_and_queue(
    draft: Draft,
    folder: DocumentFolder,
    configuration_ids: list[str],
    engine: AsyncEngine,
) -> Job:
    """Neither the file is published nor the job is created if the other fails."""
    async with engine.begin() as connection:
        job = await insert_job(connection, "document", configuration_ids)
        await insert_documents(
            connection,
            [JobDocument(job.id, draft.document.id, id) for id in configuration_ids],
        )
        # The job cannot start until the transaction ends, with the file in place.
        await asyncio.to_thread(draft.publish, folder)
    return job
