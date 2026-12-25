import pytest
from fakes import FakeEmbedder

from rag_system.chunking import PRODUCTION
from rag_system.documents import Document, DocumentFolder
from rag_system.index_health import (
    IndexCheckJobHandler,
    IndexHealthStore,
    IndexMeasurement,
    judge_measurement,
)
from rag_system.ingestion import index_document
from rag_system.job_store import JobError
from rag_system.repository import ChunkRepository


def build_measurement(**numbers):
    clear = dict.fromkeys(IndexMeasurement.__dataclass_fields__, 0)
    return IndexMeasurement(**{**clear, "total_chunks": 100, **numbers})


def test_an_index_without_problems_is_clear():
    checks = judge_measurement(build_measurement())
    assert {check.severity for check in checks} == {"ok"}


@pytest.mark.parametrize(
    ("name", "count", "severity"),
    [
        ("orphan_chunks", 1, "warning"),
        ("repeated_chunks", 5, "ok"),
        ("repeated_chunks", 6, "warning"),
        ("repeated_chunks", 21, "critical"),
        ("outdated_documents", 1, "warning"),
        ("unindexed_documents", 1, "warning"),
        ("other_model_chunks", 1, "critical"),
    ],
)
def test_each_problem_has_its_severity(name, count, severity):
    checks = judge_measurement(build_measurement(**{name: count}))
    assert {check.name: check.severity for check in checks}[name] == severity


@pytest.fixture
def folder(tmp_path):
    return DocumentFolder(tmp_path)


@pytest.fixture
def repository(engine):
    return ChunkRepository(engine, PRODUCTION.id)


@pytest.fixture
def store(engine):
    return IndexHealthStore(engine)


@pytest.fixture
def handler(folder, repository, store):
    return IndexCheckJobHandler(folder, repository, "fake", store)


@pytest.mark.integration
async def test_every_difference_with_the_folder_is_counted(
    folder, repository, store, handler
):
    old_embedder = FakeEmbedder()
    old_embedder.name = "old"
    for id, text, embedder in [
        ("same.md", "About cats", FakeEmbedder()),
        ("copy.md", "About cats", FakeEmbedder()),
        ("changed.md", "About dogs", FakeEmbedder()),
        ("gone.md", "About birds", FakeEmbedder()),
        ("old-model.md", "About fish", old_embedder),
    ]:
        await index_document(Document(id, text), PRODUCTION, repository, embedder)
    for id, text in [
        ("same.md", "About cats"),
        ("copy.md", "About cats"),
        ("changed.md", "About wolves"),
        ("old-model.md", "About fish"),
        ("new.md", "About bees"),
        ("empty.md", ""),
    ]:
        (folder.path / id).write_text(text)

    assert await handler.run(job=None) == "completed"
    health = await store.get_latest()
    assert health.total_chunks == 5
    assert {check.name: check.count for check in health.checks} == {
        "orphan_chunks": 1,
        "repeated_chunks": 1,
        # The one of the other model also has to be indexed again.
        "outdated_documents": 2,
        "unindexed_documents": 1,
        "other_model_chunks": 1,
    }
    assert health.severity == "critical"


@pytest.mark.integration
async def test_an_empty_folder_is_not_measured(store, handler):
    with pytest.raises(JobError):
        await handler.run(job=None)
    assert await store.get_latest() is None
