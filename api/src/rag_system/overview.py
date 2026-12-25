"""The part of the API that says how the system is doing."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from pydantic import BaseModel, Field

from rag_system.chunking import PRODUCTION
from rag_system.index_health import IndexHealth, IndexHealthStore
from rag_system.job_store import JobConflictError, JobStatus
from rag_system.operation import Engine, Jobs
from rag_system.operator_key import require_operator
from rag_system.usage import Usage, summarize_usage

router = APIRouter(
    prefix="/api/v1",
    dependencies=[Depends(require_operator)],
    responses={401: {"description": "The operator key is missing or wrong"}},
)


class IndexCheckResponse(BaseModel):
    """The last time that a check of the index was requested."""

    status: JobStatus
    error_code: str | None = Field(examples=["empty_folder", "interrupted", "internal"])


class IndexHealthResponse(BaseModel):
    health: IndexHealth | None = Field(description="Null if it was never measured.")
    last_check: IndexCheckResponse | None


def get_health_store(request: Request) -> IndexHealthStore:
    return request.app.state.index_health


HealthStore = Annotated[IndexHealthStore, Depends(get_health_store)]


@router.get("/usage")
async def read_usage(
    engine: Engine, days: Annotated[int, Query(ge=1, le=90)] = 7
) -> Usage:
    """Summarizes the queries of the last days."""
    return await summarize_usage(engine, days)


@router.get("/index-health")
async def read_index_health(store: HealthStore, jobs: Jobs) -> IndexHealthResponse:
    checks = await jobs.list_recent(["index_check"], limit=1)
    return IndexHealthResponse(
        health=await store.get_latest(),
        last_check=IndexCheckResponse.model_validate(checks[0], from_attributes=True)
        if checks
        else None,
    )


@router.post("/index-health/checks", status_code=202)
async def check_index(store: HealthStore, jobs: Jobs) -> IndexHealthResponse:
    """Measures the index of production in the background. It changes nothing."""
    try:
        await jobs.create("index_check", [PRODUCTION.id])
    except JobConflictError as error:
        raise HTTPException(409, str(error)) from error
    return await read_index_health(store, jobs)
