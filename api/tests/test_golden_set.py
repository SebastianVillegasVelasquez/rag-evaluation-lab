import pytest

from rag_system.documents import Document, load_documents
from rag_system.golden_set import Evidence, GoldenSetError, load_golden_set
from rag_system.settings import Settings

DOCUMENTS = [Document("a.md", "One fact. Another fact. One fact.")]


def write(tmp_path, *entries):
    path = tmp_path / "golden_set.toml"
    path.write_text(
        "\n".join(f"[[questions]]\n{entry}" for entry in entries), encoding="utf-8"
    )
    return path


def entry(id="q", quote="Another fact.", document="a.md", reference="r"):
    return (
        f'id = "{id}"\nquestion = "?"\nreference = "{reference}"\n'
        f'evidence = [{{ document = "{document}", quote = "{quote}" }}]'
    )


def test_the_evidence_is_a_position(tmp_path):
    [question] = load_golden_set(write(tmp_path, entry()), DOCUMENTS)
    assert question.evidence == (Evidence("a.md", 10, 23),)


def test_a_question_can_have_no_answer(tmp_path):
    path = write(tmp_path, 'id = "q"\nquestion = "?"')
    assert load_golden_set(path, DOCUMENTS)[0].evidence == ()


def test_every_problem_is_reported_at_once(tmp_path):
    path = write(
        tmp_path,
        entry("missing", quote="No fact"),
        entry("repeated", quote="One fact."),
        entry("empty", quote=""),
        entry("unknown", document="b.md"),
        entry("same"),
        entry("same"),
        entry("silent", reference=""),
    )
    with pytest.raises(GoldenSetError) as error:
        load_golden_set(path, DOCUMENTS)
    lines = str(error.value).splitlines()
    assert [line.split(":")[0] for line in lines] == [
        "missing",
        "repeated",
        "empty",
        "unknown",
        "same",
        "silent",
    ]


def test_the_golden_set_matches_the_corpus():
    settings = Settings()
    questions = load_golden_set(
        settings.golden_set, load_documents(settings.corpus_dir)
    )
    assert questions
