import pytest

from rag_system.chunking import CONFIGURATIONS, recursive, sentence, simple
from rag_system.documents import Document, load_documents
from rag_system.settings import Settings

every_configuration = pytest.mark.parametrize(
    "configuration", CONFIGURATIONS.values(), ids=CONFIGURATIONS
)


def texts(configuration, text):
    return [chunk.text for chunk in configuration.split(Document("a.md", text))]


@every_configuration
def test_a_chunk_knows_its_position_in_the_corpus(configuration):
    for document in load_documents(Settings().corpus_dir):
        chunks = configuration.split(document)
        assert chunks
        assert len({chunk.start for chunk in chunks}) == len(chunks)
        for chunk in chunks:
            assert document.text[chunk.start : chunk.end] == chunk.text


@every_configuration
def test_an_empty_document_has_no_chunks(configuration):
    assert texts(configuration, "") == []


def test_simple_does_not_cut_a_long_paragraph():
    text = "Short.\n\nA paragraph that is too long."
    assert texts(simple(20, 0), text) == ["Short.", "A paragraph that is too long."]


def test_sentence_ends_where_a_sentence_ends():
    text = "One two three. Four five six."
    assert texts(sentence(20, 0), text) == ["One two three", ". Four five six."]


def test_recursive_ends_where_a_word_ends():
    text = "One two three. Four five six."
    assert texts(recursive(20, 0), text) == ["One two three. Four", "five six."]
