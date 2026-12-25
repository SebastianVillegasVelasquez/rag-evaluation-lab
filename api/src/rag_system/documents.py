"""The folder with the documents that the index is built from."""

from dataclasses import dataclass
from pathlib import Path

from rag_system.readers import READERS


@dataclass(frozen=True, slots=True)
class Document:
    id: str
    text: str


class DocumentError(Exception):
    """A document cannot be read. The code identifies the reason."""

    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


@dataclass(frozen=True, slots=True)
class DocumentFolder:
    path: Path

    def list_ids(self) -> tuple[list[str], list[str]]:
        """Returns the files that can be read and those that cannot, sorted.

        Hidden files and the temporary ones of Office are ignored.
        """
        supported, unsupported = [], []
        for path in sorted(self.path.rglob("*")):
            if not path.is_file() or path.name.startswith((".", "~$")):
                continue
            is_supported = path.suffix.lower() in READERS
            ids = supported if is_supported else unsupported
            ids.append(path.relative_to(self.path).as_posix())
        return supported, unsupported

    def read(self, document_id: str) -> Document:
        """Extracts the text of a document.

        Raises:
            DocumentError: If it is missing, damaged, empty or of another format.
        """
        path = self.path / document_id
        extension = path.suffix.lower()
        if extension not in READERS:
            raise DocumentError("unsupported_format", f"{extension} is not supported")
        if not path.is_file():
            raise DocumentError("missing_file", "The file is not there")
        try:
            text = READERS[extension](path)
        except Exception as error:
            # Each library fails in its own way with a damaged file.
            raise DocumentError("unreadable", "The file cannot be read") from error
        if not text.strip():
            raise DocumentError("without_text", "The file has no text")
        return Document(document_id, text)


def load_documents(path: Path) -> list[Document]:
    """Reads every document of a folder, sorted by name.

    Raises:
        FileNotFoundError: If there are none, so that a wrong path is never taken
            for an empty corpus.
    """
    folder = DocumentFolder(path)
    document_ids, _ = folder.list_ids()
    if not document_ids:
        raise FileNotFoundError(f"There are no documents in {path}")
    return [folder.read(document_id) for document_id in document_ids]
