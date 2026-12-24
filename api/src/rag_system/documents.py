from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Document:
    id: str
    text: str


def load_documents(folder: Path) -> list[Document]:
    """Reads the Markdown files of a folder, sorted by name.

    Raises:
        FileNotFoundError: If there are none, so that a wrong path is never taken
            for an empty corpus.
    """
    paths = sorted(folder.glob("*.md"))
    if not paths:
        raise FileNotFoundError(f"There are no documents in {folder}")
    # Reading as text turns any line ending into \n, which keeps the positions of
    # the evidence valid on every system.
    return [Document(path.name, path.read_text(encoding="utf-8")) for path in paths]
