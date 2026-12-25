from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import APIRouter, Depends, FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from groq import AsyncGroq
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import create_async_engine

from rag_system.answering import Answerer
from rag_system.chunking import PRODUCTION
from rag_system.database import create_tables
from rag_system.evaluation_store import EvaluationStore
from rag_system.events import AnswerEvent
from rag_system.lab import router as lab_router
from rag_system.query_log import QueryLog
from rag_system.retrieval import build_retriever
from rag_system.settings import ApiSettings

router = APIRouter(prefix="/api/v1")


class AskRequest(BaseModel):
    question: str = Field(min_length=1)


class HealthResponse(BaseModel):
    status: str


def get_answerer(request: Request) -> Answerer:
    return request.app.state.answerer


@router.get("/health")
async def health() -> HealthResponse:
    return HealthResponse(status="ok")


@router.post("/ask")
async def ask(
    body: AskRequest, answerer: Annotated[Answerer, Depends(get_answerer)]
) -> AsyncIterator[AnswerEvent]:
    """Answers a question using only the indexed documents.

    It sends one JSON object per line, as soon as each one is ready.
    """
    async for event in answerer.answer(body.question):
        yield event


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    """Loads the models once, before accepting requests."""
    settings: ApiSettings = app.state.settings
    engine = create_async_engine(settings.database_url)
    await create_tables(engine)
    query_log = QueryLog(engine)
    app.state.answerer = Answerer(
        build_retriever(engine, settings, PRODUCTION.id),
        AsyncGroq(
            api_key=settings.llm_key.get_secret_value(),
            timeout=settings.llm_timeout_seconds,
        ),
        settings.llm_model,
        PRODUCTION.id,
        on_finished=query_log.record,
    )
    app.state.evaluation_store = EvaluationStore(engine)
    yield
    await query_log.flush()
    await engine.dispose()


def create_app(settings: ApiSettings | None = None) -> FastAPI:
    settings = settings or ApiSettings()
    app = FastAPI(
        title="RAG System",
        lifespan=lifespan,
        openapi_url="/api/v1/openapi.json",
        docs_url="/api/v1/docs",
        redoc_url=None,
    )
    app.state.settings = settings
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.allowed_origin],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(router)
    app.include_router(lab_router)
    return app
