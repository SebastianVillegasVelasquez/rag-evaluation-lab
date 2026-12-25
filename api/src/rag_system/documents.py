"""The folder with the documents that the index is built from."""

from dataclasses import dataclass
from pathlib import Path

SUPPORTED_EXTENSIONS = {".md"}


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
            is_supported = path.suffix.lower() in SUPPORTED_EXTENSIONS
            ids = supported if is_supported else unsupported
            ids.append(path.relative_to(self.path).as_posix())
        return supported, unsupported

    def read(self, document_id: str) -> Document:
        """Reads one of the supported documents.

        Raises:
            DocumentError: If it is missing, damaged or empty.
        """
        try:
            # Reading as text turns any line ending into \n, which keeps the
            # positions of the evidence valid on every system.
            text = (self.path / document_id).read_text(encoding="utf-8")
        except FileNotFoundError as error:
            raise DocumentError("missing_file", "The file is not there") from error
        except UnicodeDecodeError as error:
            raise DocumentError("unreadable", "The file is not valid UTF-8") from error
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
