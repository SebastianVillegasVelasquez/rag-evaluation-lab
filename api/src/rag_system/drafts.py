"""The files that the operator tries before indexing them."""

import os
import shutil
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID, uuid4

import numpy as np

from rag_system.documents import Document, DocumentFolder

LIFETIME = timedelta(hours=24)
# Where the files end up, inside the folder of the documents.
UPLOADS_FOLDER = "uploads"
FORBIDDEN_CHARACTERS = set('<>:"/\\|?*')


def is_valid_filename(name: str) -> bool:
    """Accepts the names that work on every system and that the folder lists."""
    return (
        0 < len(name) <= 200
        and not name.startswith((".", "~$", " "))
        and name.isprintable()
        and not FORBIDDEN_CHARACTERS & set(name)
    )


@dataclass(frozen=True, slots=True)
class Draft:
    """A file that was read, but that is not in the index yet."""

    id: UUID
    directory: Path

    @property
    def file(self) -> Path:
        [file] = (self.directory / "file").iterdir()
        return file

    @property
    def document(self) -> Document:
        text = self._text_file.read_text(encoding="utf-8")
        return Document(f"{UPLOADS_FOLDER}/{self.file.name}", text)

    @property
    def expires_at(self) -> datetime:
        # The text is written once, so its date is the one of the draft.
        created_at = datetime.fromtimestamp(self._text_file.stat().st_mtime, UTC)
        return created_at + LIFETIME

    @property
    def has_text(self) -> bool:
        return self._text_file.is_file()

    @property
    def is_available(self) -> bool:
        return self.has_text and self.expires_at > datetime.now(UTC)

    @property
    def _text_file(self) -> Path:
        return self.directory / "text.md"

    def save_text(self, text: str) -> None:
        self._text_file.write_text(text, encoding="utf-8")

    def load_embeddings(self, configuration_id: str) -> np.ndarray | None:
        path = self.directory / f"{configuration_id}.npy"
        return np.load(path) if path.is_file() else None

    def save_embeddings(self, configuration_id: str, embeddings: np.ndarray) -> None:
        # The draft may have been discarded while they were calculated.
        if self.directory.is_dir():
            np.save(self.directory / f"{configuration_id}.npy", embeddings)

    def publish(self, folder: DocumentFolder) -> None:
        """Copies the file to the folder of the documents, completely or not at all."""
        destination = folder.path / self.document.id
        destination.parent.mkdir(parents=True, exist_ok=True)
        # The folder ignores the hidden files, so it never lists a half-made copy.
        partial = destination.with_name(f".{self.id}")
        try:
            shutil.copyfile(self.file, partial)
            os.replace(partial, destination)
        finally:
            partial.unlink(missing_ok=True)


@dataclass(frozen=True, slots=True)
class DraftStore:
    """Keeps the drafts on disk for a day, outside the folder of the documents."""

    path: Path

    def create(self, filename: str, content: bytes) -> Draft:
        """Stores a file with its text, because reading a PDF is slow.

        Raises:
            DocumentError: If it has no text that can be read. It is not stored.
        """
        self._remove_expired()
        id = uuid4()
        draft = Draft(id, self.path / str(id))
        files = DocumentFolder(draft.directory / "file")
        files.path.mkdir(parents=True)
        try:
            (files.path / filename).write_bytes(content)
            draft.save_text(files.read(filename).text)
        except Exception:
            self.discard(draft)
            raise
        return draft

    def get(self, draft_id: UUID) -> Draft | None:
        draft = Draft(draft_id, self.path / str(draft_id))
        return draft if draft.is_available else None

    def discard(self, draft: Draft) -> None:
        shutil.rmtree(draft.directory, ignore_errors=True)

    def _remove_expired(self) -> None:
        if not self.path.is_dir():
            return
        for directory in self.path.iterdir():
            draft = Draft(UUID(directory.name), directory)
            # One without a text is still being read by another request.
            if draft.has_text and not draft.is_available:
                self.discard(draft)
