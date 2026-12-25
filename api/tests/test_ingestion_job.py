import pytest
from fakes import FakeEmbedder

from rag_system.chunking import PRODUCTION
from rag_system.documents import DocumentFolder
from rag_system.ingestion_job import IngestionJobHandler
from rag_system.job_documents import DocumentCounts, JobDocumentStore
from rag_system.job_store import JobError, JobStore
from rag_system.repository import ChunkRepository

pytestmark = pytest.mark.integration

OTHER = "simple-512-30"


@pytest.fixture
def folder(tmp_path):
    (tmp_path / "cats.md").write_text("About cats")
    (tmp_path / "dogs.md").write_text("About dogs")
    return DocumentFolder(tmp_path)


@pytest.fixture
def documents(engine):
    return JobDocumentStore(engine)


@pytest.fixture
def handler(engine, folder, documents):
    return IngestionJobHandler(engine, folder, FakeEmbedder(), documents)


@pytest.fixture
def create_job(engine):
    async def create(*configuration_ids, delete_missing=False):
        jobs = JobStore(engine)
        ids = configuration_ids or [PRODUCTION.id]
        job = await jobs.create("ingestion", ids, delete_missing)
        # Another one can only be created when this one has finished.
        await jobs.finish(job.id, "completed")
        return job

    return create


async def test_every_configuration_is_indexed(engine, handler, documents, create_job):
    job = await create_job(PRODUCTION.id, OTHER)
    assert await handler.run(job) == "completed"
    assert (await documents.count([job.id]))[job.id] == DocumentCounts(total=4, new=4)
    for configuration_id in (PRODUCTION.id, OTHER):
        repository = ChunkRepository(engine, configuration_id)
        assert await repository.document_ids() == {"cats.md", "dogs.md"}


async def test_only_what_changed_is_indexed_again(
    handler, folder, documents, create_job
):
    await handler.run(await create_job())
    (folder.path / "dogs.md").write_text("About wolves")
    job = await create_job()
    await handler.run(job)
    assert [
        (item.document_id, item.change) for item in await documents.list_all(job.id)
    ] == [
        ("cats.md", "unchanged"),
        ("dogs.md", "modified"),
    ]


async def test_a_failure_does_not_stop_the_rest_and_can_be_retried(
    handler, folder, documents, create_job
):
    (folder.path / "cats.md").write_bytes(b"\xff")
    job = await create_job()
    assert await handler.run(job) == "completed_with_errors"
    [cats, dogs] = await documents.list_all(job.id)
    assert (cats.status, cats.error_code) == ("failed", "unreadable")
    assert dogs.status == "indexed"

    (folder.path / "cats.md").write_text("About cats")
    handler.embedder.embedded_texts.clear()
    assert await handler.run(job) == "completed"
    [cats, _] = await documents.list_all(job.id)
    assert (cats.status, cats.error_code) == ("indexed", None)
    assert handler.embedder.embedded_texts == ["About cats"]


async def test_a_missing_document_is_removed_only_on_request(
    engine, handler, folder, documents, create_job
):
    await handler.run(await create_job())
    (folder.path / "dogs.md").unlink()
    repository = ChunkRepository(engine, PRODUCTION.id)

    job = await create_job()
    await handler.run(job)
    [_, dogs] = await documents.list_all(job.id)
    assert (dogs.status, dogs.change) == ("skipped", "deleted")
    assert await repository.has_document("dogs.md")

    await handler.run(await create_job(delete_missing=True))
    assert not await repository.has_document("dogs.md")


async def test_an_unsupported_file_is_reported(handler, folder, documents, create_job):
    (folder.path / "sheet.xlsx").write_text("")
    job = await create_job()
    assert await handler.run(job) == "completed"
    sheet = (await documents.list_all(job.id))[-1]
    assert (sheet.status, sheet.error_code) == ("skipped", "unsupported_format")


async def test_an_empty_folder_does_not_empty_the_index(
    engine, handler, folder, create_job
):
    await handler.run(await create_job())
    for path in folder.path.iterdir():
        path.unlink()
    with pytest.raises(JobError):
        await handler.run(await create_job(delete_missing=True))
    assert await ChunkRepository(engine, PRODUCTION.id).has_document("cats.md")
