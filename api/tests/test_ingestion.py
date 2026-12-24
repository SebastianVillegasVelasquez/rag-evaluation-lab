"""Against a real PostgreSQL, in a database of its own."""

import numpy as np
import pytest
from sqlalchemy import make_url, text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import create_async_engine

from rag_system.chunking import CONFIGURATIONS, PRODUCTION
from rag_system.documents import Document
from rag_system.ingestion import ingest_documents
from rag_system.models import EMBEDDING_DIMENSIONS
from rag_system.repository import ChunkRepository, create_tables
from rag_system.settings import Settings

pytestmark = pytest.mark.integration

CATS = Document("cats.md", "About cats")
DOGS = Document("dogs.md", "About dogs")


class FakeEmbedder:
    """Texts about cats point one way, and the rest point another way."""

    name = "fake"

    def __init__(self):
        self.embedded_texts = []

    def embed_passages(self, texts):
        self.embedded_texts += texts
        return np.array([self.embed_question(text) for text in texts])

    def embed_question(self, question):
        return np.eye(EMBEDDING_DIMENSIONS)[0 if "cats" in question else 1]


@pytest.fixture
async def engine():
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
def repository(engine):
    return ChunkRepository(engine, PRODUCTION.id)


@pytest.fixture
def embedder():
    return FakeEmbedder()


async def test_only_what_changed_is_embedded(repository, embedder):
    report = await ingest_documents([CATS, DOGS], PRODUCTION, repository, embedder)
    assert report.new == ["cats.md", "dogs.md"]

    embedder.embedded_texts.clear()
    wolves = Document("dogs.md", "About wolves")
    report = await ingest_documents([CATS, wolves], PRODUCTION, repository, embedder)
    assert report.unchanged == ["cats.md"]
    assert report.modified == ["dogs.md"]
    assert embedder.embedded_texts == ["About wolves"]


async def test_another_model_embeds_everything_again(repository, embedder):
    await ingest_documents([CATS], PRODUCTION, repository, embedder)
    embedder.name = "another"
    report = await ingest_documents([CATS], PRODUCTION, repository, embedder)
    assert report.modified == ["cats.md"]


async def test_missing_documents_are_deleted_only_on_request(repository, embedder):
    await ingest_documents([CATS, DOGS], PRODUCTION, repository, embedder)
    report = await ingest_documents([CATS], PRODUCTION, repository, embedder)
    assert report.missing == ["dogs.md"]
    assert await repository.document_ids() == {"cats.md", "dogs.md"}

    await ingest_documents(
        [CATS], PRODUCTION, repository, embedder, delete_missing=True
    )
    assert await repository.document_ids() == {"cats.md"}


async def test_search_returns_the_closest_first(repository, embedder):
    await ingest_documents([DOGS, CATS], PRODUCTION, repository, embedder)
    chunks = await repository.search(embedder.embed_question("cats"), limit=2)
    assert [chunk.document_id for chunk in chunks] == ["cats.md", "dogs.md"]


async def test_configurations_do_not_share_chunks(engine, repository, embedder):
    await ingest_documents([CATS], PRODUCTION, repository, embedder)
    for id in CONFIGURATIONS.keys() - {PRODUCTION.id}:
        assert await ChunkRepository(engine, id).document_ids() == set()


async def test_a_failed_write_keeps_the_previous_chunks(repository, embedder):
    await ingest_documents([CATS], PRODUCTION, repository, embedder)
    chunks = PRODUCTION.split(CATS)
    with pytest.raises(DBAPIError):
        await repository.replace_document("cats.md", chunks, np.zeros((1, 3)), "fake")
    assert await repository.load_chunks("cats.md", "fake") == chunks
