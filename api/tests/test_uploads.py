from uuid import uuid4

import pytest

from rag_system import uploads
from rag_system.chunking import PRODUCTION
from rag_system.documents import Document
from rag_system.ingestion import index_document
from rag_system.ingestion_job import IngestionJobHandler
from rag_system.repository import ChunkRepository

pytestmark = pytest.mark.integration

INDEX = {"configuration_ids": [PRODUCTION.id]}


async def upload(client, content="About cats", name="a.md"):
    return await client.post("/uploads", files={"file": (name, content)})


async def test_a_document_is_read_without_indexing_it(client, engine):
    response = await upload(client)
    draft = response.json()
    assert response.status_code == 201
    assert (draft["document_id"], draft["character_count"]) == ("uploads/a.md", 10)
    assert not draft["replaces_existing"]
    assert draft["similar_documents"] == []
    assert not await ChunkRepository(engine, PRODUCTION.id).document_ids()


@pytest.mark.parametrize(
    ("name", "content", "status"),
    [
        ("a.xlsx", "text", 415),
        ("a.md", " ", 422),
        ("a.pdf", "not a PDF", 422),
        ("a.docx", "not a Word file", 422),
        (".a.md", "text", 422),
        ("a.md", "a larger text", 413),
    ],
)
async def test_a_file_that_cannot_be_indexed_is_rejected(
    client, monkeypatch, name, content, status
):
    monkeypatch.setattr(uploads, "MAX_BYTES", 12 if status == 413 else 100)
    assert (await upload(client, content, name)).status_code == status


async def test_an_indexed_document_with_the_same_text_is_found(client, app, engine):
    await index_document(
        Document("cats.md", "About cats"),
        PRODUCTION,
        ChunkRepository(engine, PRODUCTION.id),
        app.state.embedder,
    )
    draft = (await upload(client)).json()
    assert draft["similar_documents"] == [{"document_id": "cats.md", "similarity": 1}]


async def test_the_preview_shows_how_the_document_is_cut(client):
    # 60 words of 9 characters, which need three chunks of 256.
    text = " ".join(f"word{number:04}" for number in range(60))
    draft = (await upload(client, text)).json()
    path = f"/uploads/{draft['id']}/chunks?configuration_id={PRODUCTION.id}"
    preview = (await client.get(path)).json()
    [first, second, third] = preview.pop("chunks")
    assert preview == {
        "chunk_count": 3,
        "average_tokens": 21,
        "min_tokens": 8,
        "max_tokens": 28,
        "truncated_count": 0,
    }
    assert (first["overlap"], second["overlap"]) == (0, 17)
    assert first["text"].endswith(second["text"][:17])
    assert third["index"] == 2

    page = (await client.get(f"{path}&offset=1&limit=1")).json()
    assert page["chunks"] == [second]


async def test_a_long_chunk_is_reported_as_truncated(client):
    draft = (await upload(client, "a " * 45)).json()
    preview = await client.get(
        f"/uploads/{draft['id']}/chunks?configuration_id={PRODUCTION.id}"
    )
    assert preview.json()["truncated_count"] == 1


async def test_only_the_first_search_embeds_the_document(client, app):
    draft = (await upload(client, f"{'About dogs ' * 23}\n\nAbout cats")).json()
    body = {
        "configuration_id": PRODUCTION.id,
        "question": "Where are the cats?",
        "limit": 1,
    }
    path = f"/uploads/{draft['id']}/search"
    [found] = (await client.post(path, json=body)).json()
    assert (found["text"], found["score"]) == ("About cats", 1)
    app.state.embedder.embedded_texts.clear()
    assert (await client.post(path, json=body)).json() == [found]
    assert app.state.embedder.embedded_texts == []


async def test_a_draft_is_indexed_by_a_job(client, app, engine):
    draft = (await upload(client)).json()
    response = await client.post(f"/uploads/{draft['id']}/index", json=INDEX)
    assert response.status_code == 202
    job = response.json()
    assert (job["kind"], job["counts"]["pending"]) == ("document", 1)

    # Another document of the folder is not touched.
    (app.state.document_folder.path / "other.md").write_text("About dogs")
    handler = IngestionJobHandler(
        engine, app.state.document_folder, app.state.embedder, app.state.job_documents
    )
    assert await handler.run(await app.state.jobs.get(job["id"])) == "completed"
    repository = ChunkRepository(engine, PRODUCTION.id)
    assert await repository.document_ids() == {"uploads/a.md"}
    assert (await client.delete(f"/uploads/{draft['id']}")).status_code == 404


async def test_replacing_a_document_needs_confirmation(client, app):
    first = (await upload(client, "old")).json()
    await client.post(f"/uploads/{first['id']}/index", json=INDEX)
    second = (await upload(client, "new")).json()
    assert second["replaces_existing"]

    path = f"/uploads/{second['id']}/index"
    assert (await client.post(path, json=INDEX)).status_code == 409
    assert app.state.document_folder.read("uploads/a.md").text == "old"
    replaced = await client.post(path, json={**INDEX, "replace": True})
    assert replaced.status_code == 202
    assert app.state.document_folder.read("uploads/a.md").text == "new"


async def test_a_file_that_cannot_be_published_creates_no_job(client, app, monkeypatch):
    draft = (await upload(client)).json()
    # A file where the folder should be.
    (app.state.document_folder.path / "uploads").write_text("")
    with pytest.raises(OSError):
        await client.post(f"/uploads/{draft['id']}/index", json=INDEX)
    assert (await client.get("/jobs")).json() == []


async def test_a_draft_can_be_discarded(client):
    draft = (await upload(client)).json()
    path = f"/uploads/{draft['id']}"
    assert (await client.delete(path)).status_code == 204
    assert (await client.delete(path)).status_code == 404


async def test_the_uploads_need_the_operator_key(client):
    client.headers["Authorization"] = "Bearer wrong"
    assert (await upload(client)).status_code == 401
    assert (await client.delete(f"/uploads/{uuid4()}")).status_code == 401
