"""The questions with a known answer, and where in the documents it is."""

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
    evidence: tuple[Evidence, ...]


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
            document_id, quote = item["document"], item["quote"]
            text = texts.get(document_id, "")
            times = text.count(quote)
            if times != 1:
                problems.append(
                    f"{entry['id']}: found {times} times in {document_id}: {quote}"
                )
                continue
            start = text.index(quote)
            evidence.append(Evidence(document_id, start, start + len(quote)))
        questions.append(
            Question(
                entry["id"], entry["question"], entry["reference"], tuple(evidence)
            )
        )

    if problems:
        raise GoldenSetError("\n".join(problems))
    return questions
