"""The part of the API that changes the index. It needs the operator key."""

import asyncio
from dataclasses import asdict
from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import AfterValidator, BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.chunking import CONFIGURATIONS
from rag_system.documents import DocumentFolder
from rag_system.job_documents import (
    DocumentChange,
    DocumentCounts,
    DocumentStatus,
    JobDocumentStore,
)
from rag_system.job_store import Job, JobConflictError, JobKind, JobStatus, JobStore
from rag_system.operator_key import require_operator

router = APIRouter(
    prefix="/api/v1",
    dependencies=[Depends(require_operator)],
    responses={401: {"description": "The operator key is missing or wrong"}},
)


def check_configurations(ids: list[str]) -> list[str]:
    if unknown := sorted(set(ids) - CONFIGURATIONS.keys()):
        raise ValueError(f"Unknown configurations: {', '.join(unknown)}")
    return list(dict.fromkeys(ids))


ConfigurationIds = Annotated[
    list[str], Field(min_length=1), AfterValidator(check_configurations)
]


class FolderResponse(BaseModel):
    """The files in the folder of the documents."""

    supported_count: int
    unsupported: list[str]


class IngestionRequest(BaseModel):
    configuration_ids: ConfigurationIds
    delete_missing: bool = Field(
        default=False,
        description="Remove from the index the documents that left the folder.",
    )


class JobResponse(BaseModel):
    id: int
    kind: JobKind
    status: JobStatus
    configuration_ids: list[str]
    delete_missing: bool
    cancel_requested: bool
    created_at: datetime
    started_at: datetime | None
    finished_at: datetime | None
    error_code: str | None = Field(examples=["empty_folder", "interrupted", "internal"])
    error_message: str | None
    counts: DocumentCounts


class JobDocumentResponse(BaseModel):
    document_id: str
    configuration_id: str
    status: DocumentStatus
    change: DocumentChange | None
    chunk_count: int | None
    error_code: str | None = Field(
        examples=["missing_file", "unreadable", "without_text", "unsupported_format"]
    )
    error_message: str | None


def get_engine(request: Request) -> AsyncEngine:
    return request.app.state.engine


def get_folder(request: Request) -> DocumentFolder:
    return request.app.state.document_folder


def get_jobs(request: Request) -> JobStore:
    return request.app.state.jobs


def get_documents(request: Request) -> JobDocumentStore:
    return request.app.state.job_documents


Engine = Annotated[AsyncEngine, Depends(get_engine)]
Folder = Annotated[DocumentFolder, Depends(get_folder)]
Jobs = Annotated[JobStore, Depends(get_jobs)]
Documents = Annotated[JobDocumentStore, Depends(get_documents)]


async def get_job(job_id: int, jobs: Jobs) -> Job:
    job = await jobs.get(job_id)
    if job is None:
        raise HTTPException(404, f"Job {job_id} does not exist")
    return job


ExistingJob = Annotated[Job, Depends(get_job)]


@router.get("/operator", status_code=204)
async def check_operator_key() -> None:
    """Only tells whether the key is right."""


@router.get("/folder")
async def describe_folder(folder: Folder) -> FolderResponse:
    supported, unsupported = await asyncio.to_thread(folder.list_ids)
    return FolderResponse(supported_count=len(supported), unsupported=unsupported)


@router.post("/ingestions", status_code=202)
async def start_ingestion(
    body: IngestionRequest, jobs: Jobs, documents: Documents
) -> JobResponse:
    """Brings the index up to date with the folder, in the background."""
    try:
        job = await jobs.create(
            "ingestion", body.configuration_ids, body.delete_missing
        )
    except JobConflictError as error:
        raise HTTPException(409, str(error)) from error
    return await describe_job(job.id, jobs, documents)


@router.get("/jobs")
async def list_jobs(
    jobs: Jobs,
    documents: Documents,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> list[JobResponse]:
    """Those that change the index. The most recent one first."""
    recent = await jobs.list_recent(["ingestion", "document"], limit)
    counts = await documents.count([job.id for job in recent])
    return [JobResponse(**asdict(job), counts=counts[job.id]) for job in recent]


@router.get("/jobs/{job_id}/documents")
async def list_job_documents(
    job: ExistingJob, documents: Documents
) -> list[JobDocumentResponse]:
    """Those that did not change are left out: the job already counts them."""
    return [
        JobDocumentResponse.model_validate(document, from_attributes=True)
        for document in await documents.list_all(job.id)
        if document.status != "unchanged"
    ]


@router.post("/jobs/{job_id}/cancel", status_code=202)
async def cancel_job(job: ExistingJob, jobs: Jobs, documents: Documents) -> JobResponse:
    """What was already indexed stays in the index."""
    try:
        await jobs.cancel(job.id)
    except JobConflictError as error:
        raise HTTPException(409, str(error)) from error
    return await describe_job(job.id, jobs, documents)


@router.post("/jobs/{job_id}/retry", status_code=202)
async def retry_job(job: ExistingJob, jobs: Jobs, documents: Documents) -> JobResponse:
    """Repeats only what the job did not complete."""
    try:
        await jobs.retry(job.id)
    except JobConflictError as error:
        raise HTTPException(409, str(error)) from error
    return await describe_job(job.id, jobs, documents)


async def describe_job(
    job_id: int, jobs: JobStore, documents: JobDocumentStore
) -> JobResponse:
    job = await get_job(job_id, jobs)
    counts = await documents.count([job_id])
    return JobResponse(**asdict(job), counts=counts[job_id])
