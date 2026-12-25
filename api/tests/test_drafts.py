import os
import time
from uuid import uuid4

import numpy as np
import pytest

from rag_system.documents import DocumentError, DocumentFolder
from rag_system.drafts import LIFETIME, DraftStore, is_valid_filename


@pytest.fixture
def store(tmp_path):
    return DraftStore(tmp_path / "drafts")


def expire(draft):
    before = time.time() - LIFETIME.total_seconds() - 1
    os.utime(draft.directory / "text.md", (before, before))


@pytest.mark.parametrize("name", ["a.md", "Año 2026 (final).pdf"])
def test_a_plain_name_is_valid(name):
    assert is_valid_filename(name)


@pytest.mark.parametrize(
    "name", ["", ".a.md", "~$a.docx", "../a.md", "a\\b.md", "a\n.md", "a" * 201]
)
def test_a_name_that_leaves_the_folder_or_is_ignored_is_not_valid(name):
    assert not is_valid_filename(name)


def test_a_draft_is_found_again(store):
    created = store.create("a.md", "Sólo texto".encode())
    draft = store.get(created.id)
    assert (draft.document.id, draft.document.text) == ("uploads/a.md", "Sólo texto")
    assert store.get(uuid4()) is None


def test_a_file_without_text_leaves_nothing(store):
    with pytest.raises(DocumentError):
        store.create("a.md", b" ")
    assert list(store.path.iterdir()) == []


def test_a_draft_expires(store):
    draft = store.create("a.md", b"text")
    expire(draft)
    assert store.get(draft.id) is None
    store.create("b.md", b"text")
    assert not draft.directory.exists()


def test_the_embeddings_of_a_discarded_draft_are_not_saved(store):
    draft = store.create("a.md", b"text")
    assert draft.load_embeddings("simple-512-30") is None
    draft.save_embeddings("simple-512-30", np.ones(2))
    assert draft.load_embeddings("simple-512-30").tolist() == [1, 1]
    store.discard(draft)
    draft.save_embeddings("simple-512-30", np.ones(2))
    assert not draft.directory.exists()


def test_publishing_replaces_the_file(store, tmp_path):
    folder = DocumentFolder(tmp_path / "folder")
    for text in ("old", "new"):
        store.create("a.md", text.encode()).publish(folder)
    assert folder.list_ids() == (["uploads/a.md"], [])
    assert folder.read("uploads/a.md").text == "new"
    assert len(list((folder.path / "uploads").iterdir())) == 1
