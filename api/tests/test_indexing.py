"""Against a real PostgreSQL, in a database of its own."""

import numpy as np
import psycopg
import pytest

from rag_system.chunking import CONFIGURATIONS
from rag_system.documents import Document
from rag_system.indexing import index_documents
from rag_system.models import DIMENSIONS
from rag_system.settings import Settings
from rag_system.store import Store

pytestmark = pytest.mark.integration

FIRST, SECOND = CONFIGURATIONS["simple-512-30"], CONFIGURATIONS["recursive-256-20"]
CATS, DOGS = Document("cats.md", "cat " * 100), Document("dogs.md", "dog " * 100)


class FakeEmbedder:
    """Texts about cats point one way, and the rest point another way."""

    name = "fake"

    def __init__(self):
        self.embedded = 0

    def passages(self, texts):
        self.embedded += len(texts)
        return np.array([self.question(text) for text in texts])

    def question(self, text):
        return np.eye(DIMENSIONS, dtype=np.float32)[0 if "cat" in text else 1]


@pytest.fixture(scope="module")
def database_url():
    url = Settings().database_url
    with psycopg.connect(url, autocommit=True) as connection:
        connection.execute("DROP DATABASE IF EXISTS rag_test")
        connection.execute("CREATE DATABASE rag_test")
        yield psycopg.conninfo.make_conninfo(url, dbname="rag_test")
        connection.execute("DROP DATABASE rag_test WITH (FORCE)")


@pytest.fixture
def store(database_url):
    with Store.open(database_url) as store:
        for configuration in CONFIGURATIONS:
            for document in store.fingerprints(configuration):
                store.delete_document(configuration, document)
        yield store


def test_only_what_changed_is_embedded_again(store):
    embedder = FakeEmbedder()
    report = index_documents([CATS, DOGS], FIRST, store, embedder)
    assert report.new == ["cats.md", "dogs.md"]

    embedder.embedded = 0
    changed = Document("dogs.md", "wolf")
    report = index_documents([CATS, changed], FIRST, store, embedder)
    assert (report.unchanged, report.modified) == (["cats.md"], ["dogs.md"])
    assert embedder.embedded == 1
    texts = [chunk.text for chunk in store.search(FIRST.id, embedder.question(""), 9)]
    assert texts.count("wolf") == 1
    assert not any("dog" in text for text in texts)


def test_another_model_indexes_everything_again(store):
    embedder = FakeEmbedder()
    index_documents([CATS], FIRST, store, embedder)
    embedder.name = "other"
    assert index_documents([CATS], FIRST, store, embedder).modified == ["cats.md"]


def test_missing_documents_are_deleted_only_when_asked(store):
    embedder = FakeEmbedder()
    index_documents([CATS, DOGS], FIRST, store, embedder)
    assert index_documents([CATS], FIRST, store, embedder).missing == ["dogs.md"]
    assert set(store.fingerprints(FIRST.id)) == {"cats.md", "dogs.md"}
    index_documents([CATS], FIRST, store, embedder, delete_missing=True)
    assert set(store.fingerprints(FIRST.id)) == {"cats.md"}


def test_the_search_stays_in_its_configuration(store):
    embedder = FakeEmbedder()
    index_documents([CATS, DOGS], FIRST, store, embedder)
    index_documents([DOGS], SECOND, store, embedder)
    best = store.search(FIRST.id, embedder.question("cat"), 1)[0]
    assert (best.document, best.score) == ("cats.md", pytest.approx(1))
    assert {
        chunk.document for chunk in store.search(SECOND.id, embedder.question(""), 9)
    } == {"dogs.md"}


def test_a_failed_document_keeps_its_previous_chunks(store):
    embedder = FakeEmbedder()
    index_documents([CATS], FIRST, store, embedder)
    before = store.fingerprints(FIRST.id)
    wrong_size = np.zeros((1, 3), dtype=np.float32)
    with pytest.raises(psycopg.Error):
        store.replace_document(
            FIRST.id, "cats.md", "new", FIRST.split(CATS), wrong_size
        )
    assert store.fingerprints(FIRST.id) == before
    assert store.search(FIRST.id, embedder.question("cat"), 1)
