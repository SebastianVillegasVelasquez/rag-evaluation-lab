import pytest

from rag_system.documents import DocumentError, DocumentFolder, load_documents


@pytest.fixture
def folder(tmp_path):
    return DocumentFolder(tmp_path)


def test_the_files_are_told_apart_by_their_extension(folder):
    (folder.path / "more").mkdir()
    for name in ["b.md", "more/a.MD", "sheet.xlsx", ".hidden.md", "~$b.md"]:
        (folder.path / name).write_text("text")
    assert folder.list_ids() == (["b.md", "more/a.MD"], ["sheet.xlsx"])


@pytest.mark.parametrize(
    ("content", "code"),
    [(None, "missing_file"), (b"\xff\xfe", "unreadable"), (b" \n", "without_text")],
)
def test_the_error_says_why_a_document_cannot_be_read(folder, content, code):
    if content is not None:
        (folder.path / "a.md").write_bytes(content)
    with pytest.raises(DocumentError) as caught:
        folder.read("a.md")
    assert caught.value.code == code


def test_an_empty_folder_is_an_error(tmp_path):
    with pytest.raises(FileNotFoundError):
        load_documents(tmp_path)
