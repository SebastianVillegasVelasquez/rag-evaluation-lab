"""The questions with a known answer, and where in the documents it is."""

import hashlib
import tomllib
from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import Path

from rag_system.documents import Document


class GoldenSetError(ValueError):
    """Lists every problem of the file, so they can be fixed at once."""


@dataclass(frozen=True, slots=True)
class Evidence:
    """A position in a document. It does not depend on how the document is cut."""

    document_id: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    text: str
    reference: str
    evidence: tuple[Evidence, ...] = ()


def load_golden_set(path: Path, documents: Iterable[Document]) -> list[Question]:
    """Reads the questions and finds their quotes in the documents.

    Raises:
        GoldenSetError: If a quote does not appear exactly once in its document.
    """
    texts = {document.id: document.text for document in documents}
    questions = []
    problems = []

    for entry in tomllib.loads(path.read_text(encoding="utf-8"))["questions"]:
        evidence = []
        for item in entry["evidence"]:
            text = texts.get(item["document"], "")
            times = text.count(item["quote"])
            if times == 1:
                evidence.append(locate_quote(item["quote"], item["document"], text))
            else:
                problems.append(f"{entry['id']}: found {times} times: {item}")
        questions.append(
            Question(
                id=entry["id"],
                text=entry["question"],
                reference=entry["reference"],
                evidence=tuple(evidence),
            )
        )

    if problems:
        raise GoldenSetError("\n".join(problems))
    return questions


def load_questions(path: Path) -> list[Question]:
    """Reads the questions without the evidence, which only the search needs."""
    return [
        Question(entry["id"], entry["question"], entry["reference"])
        for entry in tomllib.loads(path.read_text(encoding="utf-8"))["questions"]
    ]


def golden_set_version(path: Path) -> str:
    """Changes when the file does."""
    return hashlib.sha256(path.read_text(encoding="utf-8").encode()).hexdigest()[:12]


def locate_quote(quote: str, document_id: str, text: str) -> Evidence:
    start = text.index(quote)
    return Evidence(document_id, start, start + len(quote))
