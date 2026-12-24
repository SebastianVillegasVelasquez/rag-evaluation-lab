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
    """A position in a document. Unlike a chunk, it is the same for every cut."""

    document: str
    start: int
    end: int


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    text: str
    reference: str | None
    # Empty when the documents do not answer the question.
    evidence: tuple[Evidence, ...]


def load_golden_set(path: Path, documents: Iterable[Document]) -> list[Question]:
    """Reads the questions and finds each quote in its document.

    Raises:
        GoldenSetError: If a quote is missing or repeated, if an id is repeated or
            if a question with evidence has no reference answer.
    """
    texts = {document.id: document.text for document in documents}
    questions: dict[str, Question] = {}
    problems = []
    for entry in tomllib.loads(path.read_text(encoding="utf-8"))["questions"]:
        id = entry["id"]
        evidence = []
        for item in entry.get("evidence", []):
            document, quote = item["document"], item["quote"]
            count = texts.get(document, "").count(quote) if quote else 0
            if count != 1:
                problems.append(f"{id}: found {count} times in {document}: {quote!r}")
                continue
            start = texts[document].index(quote)
            evidence.append(Evidence(document, start, start + len(quote)))
        if id in questions:
            problems.append(f"{id}: repeated id")
        if entry.get("evidence") and not entry.get("reference"):
            problems.append(f"{id}: has evidence but no reference answer")
        questions[id] = Question(
            id, entry["question"], entry.get("reference"), tuple(evidence)
        )
    if problems:
        raise GoldenSetError("\n".join(problems))
    return list(questions.values())
