import pytest

from rag_system.documents import Document, load_documents
from rag_system.golden_set import (
    Evidence,
    GoldenSetError,
    golden_set_version,
    load_golden_set,
)
from rag_system.settings import Settings

DOCUMENTS = [Document("a.md", "One fact. Another fact. One fact.")]


def write(folder, *quotes, document="a.md"):
    path = folder / "golden_set.toml"
    evidence = ", ".join(
        f'{{ document = "{document}", quote = "{quote}" }}' for quote in quotes
    )
    path.write_text(
        "[[questions]]\n"
        'id = "facts"\nquestion = "Which?"\nreference = "Another"\n'
        f"evidence = [{evidence}]"
    )
    return path


def test_a_quote_becomes_a_position(tmp_path):
    [question] = load_golden_set(write(tmp_path, "Another fact."), DOCUMENTS)
    assert question.evidence == (Evidence("a.md", 10, 23),)


def test_every_wrong_quote_is_reported(tmp_path):
    with pytest.raises(GoldenSetError) as error:
        load_golden_set(write(tmp_path, "No fact", "One fact."), DOCUMENTS)
    assert "found 0 times" in str(error.value)
    assert "found 2 times" in str(error.value)


def test_an_unknown_document_is_reported(tmp_path):
    path = write(tmp_path, "Another fact.", document="b.md")
    with pytest.raises(GoldenSetError, match="found 0 times"):
        load_golden_set(path, DOCUMENTS)


def test_the_golden_set_matches_the_corpus():
    settings = Settings()
    documents = load_documents(settings.corpus_dir)
    assert len(load_golden_set(settings.golden_set, documents)) == 30


def test_the_version_changes_with_the_questions(tmp_path):
    before = golden_set_version(write(tmp_path, "One fact."))
    after = golden_set_version(write(tmp_path, "Another fact."))
    assert before != after
