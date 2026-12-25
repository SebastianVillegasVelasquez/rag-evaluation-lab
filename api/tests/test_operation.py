import httpx
import pytest

from rag_system.api import create_app
from rag_system.documents import DocumentFolder
from rag_system.job_documents import JobDocument, JobDocumentStore
from rag_system.job_store import JobStore
from rag_system.settings import ApiSettings

pytestmark = pytest.mark.integration

KEY = "a key for the tests"
INGESTION = {"configuration_ids": ["simple-512-30"]}


@pytest.fixture
def app(engine, tmp_path):
    app = create_app(ApiSettings(llm_key="test", llm_model="test", operator_key=KEY))
    app.state.jobs = JobStore(engine)
    app.state.job_documents = JobDocumentStore(engine)
    app.state.document_folder = DocumentFolder(tmp_path)
    return app


@pytest.fixture
async def client(app):
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app),
        base_url="http://test/api/v1",
        headers={"Authorization": f"Bearer {KEY}"},
    ) as client:
        yield client


async def test_the_right_key_is_accepted(client):
    assert (await client.get("/operator")).status_code == 204


@pytest.mark.parametrize("path", ["/operator", "/folder", "/jobs", "/jobs/1/documents"])
async def test_a_wrong_key_is_rejected(client, path):
    client.headers["Authorization"] = "Bearer wrong"
    assert (await client.get(path)).status_code == 401


async def test_a_server_without_a_key_does_not_say_it(client, app):
    client.headers["Authorization"] = "Bearer wrong"
    wrong = await client.get("/operator")
    app.state.settings = ApiSettings(llm_key="", llm_model="", operator_key="")
    client.headers["Authorization"] = "Bearer "
    missing = await client.get("/operator")
    assert (missing.status_code, missing.json()) == (401, wrong.json())


async def test_the_folder_lists_what_cannot_be_read(client, tmp_path):
    (tmp_path / "a.md").write_text("text")
    (tmp_path / "b.xlsx").write_text("")
    assert (await client.get("/folder")).json() == {
        "supported_count": 1,
        "unsupported": ["b.xlsx"],
    }


async def test_an_ingestion_waits_in_the_queue(client):
    response = await client.post("/ingestions", json=INGESTION)
    assert response.status_code == 202
    [job] = (await client.get("/jobs")).json()
    assert job == response.json()
    assert (job["status"], job["counts"]["total"]) == ("queued", 0)


async def test_two_ingestions_cannot_be_active(client):
    first = (await client.post("/ingestions", json=INGESTION)).json()
    assert (await client.post("/ingestions", json=INGESTION)).status_code == 409

    cancelled = await client.post(f"/jobs/{first['id']}/cancel")
    assert cancelled.json()["status"] == "cancelled"
    assert (await client.post("/ingestions", json=INGESTION)).status_code == 202


@pytest.mark.parametrize("ids", [[], ["unknown-1-2"]])
async def test_an_ingestion_needs_known_configurations(client, ids):
    response = await client.post("/ingestions", json={"configuration_ids": ids})
    assert response.status_code == 422


async def test_unchanged_documents_are_only_counted(client, app):
    job = (await client.post("/ingestions", json=INGESTION)).json()
    await app.state.job_documents.add(
        [
            JobDocument(job["id"], "a.md", "simple-512-30", "unchanged", "unchanged"),
            JobDocument(job["id"], "b.md", "simple-512-30", "indexed", "new", 3),
        ]
    )
    [document] = (await client.get(f"/jobs/{job['id']}/documents")).json()
    assert (document["document_id"], document["chunk_count"]) == ("b.md", 3)
    [job] = (await client.get("/jobs")).json()
    assert (job["counts"]["total"], job["counts"]["unchanged"]) == (2, 1)


async def test_only_a_job_that_ended_with_errors_is_retried(client, app):
    job = (await client.post("/ingestions", json=INGESTION)).json()
    retry = f"/jobs/{job['id']}/retry"
    assert (await client.post(retry)).status_code == 409

    await app.state.jobs.finish(job["id"], "completed_with_errors")
    assert (await client.post(f"/jobs/{job['id']}/cancel")).status_code == 409
    assert (await client.post(retry)).json()["status"] == "queued"


async def test_an_unknown_job_is_not_found(client):
    assert (await client.get("/jobs/9/documents")).status_code == 404
