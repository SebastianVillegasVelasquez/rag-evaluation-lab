import httpx
import pytest
from fakes import FakeEmbedder
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from rag_system.api import create_app
from rag_system.database import create_tables
from rag_system.documents import DocumentFolder
from rag_system.drafts import DraftStore
from rag_system.evaluation_store import EvaluationStore
from rag_system.index_health import IndexHealthStore
from rag_system.job_documents import JobDocumentStore
from rag_system.job_store import JobStore
from rag_system.settings import ApiSettings, Settings

KEY = "a key for the tests"


@pytest.fixture
async def engine():
    """A real PostgreSQL, with an empty database for every test."""
    url = make_url(Settings().database_url)
    server = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with server.connect() as connection:
        await connection.execute(text("DROP DATABASE IF EXISTS rag_test"))
        await connection.execute(text("CREATE DATABASE rag_test"))
        engine = create_async_engine(url.set(database="rag_test"))
        await create_tables(engine)
        yield engine
        await engine.dispose()
        await connection.execute(text("DROP DATABASE rag_test"))
    await server.dispose()


@pytest.fixture
def app(engine, tmp_path):
    """The API with an empty folder, without the models nor the job runner."""
    (tmp_path / "folder").mkdir()
    app = create_app(ApiSettings(llm_key="test", llm_model="test", operator_key=KEY))
    app.state.engine = engine
    app.state.embedder = FakeEmbedder()
    app.state.drafts = DraftStore(tmp_path / "drafts")
    app.state.evaluation_store = EvaluationStore(engine)
    app.state.index_health = IndexHealthStore(engine)
    app.state.jobs = JobStore(engine)
    app.state.job_documents = JobDocumentStore(engine)
    app.state.document_folder = DocumentFolder(tmp_path / "folder")
    return app


@pytest.fixture
async def client(app):
    """Calls the API with the operator key."""
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://test/api/v1",
        headers={"Authorization": f"Bearer {KEY}"},
    ) as client:
        yield client
