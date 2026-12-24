"""Ways of cutting a document. Every chunk keeps its position in the original text."""

import re
from collections.abc import Callable, Iterator
from dataclasses import dataclass

type Span = tuple[int, int]

PARAGRAPH = re.compile(r"\n\s*\n")
LINE = re.compile(r"\n")
SENTENCE = re.compile(r"(?<=[.!?:])\s+|\n\s*\n")
WORD = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class Chunk:
    start: int
    end: int
    text: str


def fixed_size(text: str, size: int, overlap: int) -> Iterator[Span]:
    """Cuts every 'size' characters, wherever that falls."""
    start = 0
    while start < len(text):
        yield start, min(start + size, len(text))
        if start + size >= len(text):
            return
        start += size - overlap


def by_sentence(text: str, size: int, overlap: int) -> Iterator[Span]:
    """Groups whole sentences. One that does not fit alone is cut by words."""
    pieces = []
    for start, end in _pieces(text, (0, len(text)), SENTENCE):
        if end - start <= size:
            pieces.append((start, end))
        else:
            words = _pieces(text, (start, end), WORD)
            pieces += [part for word in words for part in _cut(word, size)]
    return _merge(pieces, size, overlap)


def recursive(text: str, size: int, overlap: int) -> Iterator[Span]:
    """Keeps paragraphs together, then lines, then sentences, then words."""
    separators = [PARAGRAPH, LINE, SENTENCE, WORD]
    return _recursive(text, (0, len(text)), size, overlap, separators)


def _recursive(
    text: str, span: Span, size: int, overlap: int, separators: list[re.Pattern[str]]
) -> Iterator[Span]:
    if not separators:
        yield from _cut(span, size)
        return
    fitting = []
    for piece in _pieces(text, span, separators[0]):
        if piece[1] - piece[0] <= size:
            fitting.append(piece)
            continue
        # What is too long is cut on its own, without mixing it with its neighbours.
        yield from _merge(fitting, size, overlap)
        fitting = []
        yield from _recursive(text, piece, size, overlap, separators[1:])
    yield from _merge(fitting, size, overlap)


def _pieces(text: str, span: Span, separator: re.Pattern[str]) -> Iterator[Span]:
    start, end = span
    for match in separator.finditer(text, start, end):
        if match.start() > start:
            yield start, match.start()
        start = match.end()
    if start < end:
        yield start, end


def _cut(span: Span, size: int) -> Iterator[Span]:
    start, end = span
    for position in range(start, end, size):
        yield position, min(position + size, end)


def _merge(pieces: list[Span], size: int, overlap: int) -> Iterator[Span]:
    """Joins consecutive pieces while they fit.

    A chunk repeats the last pieces of the previous one if they fit in 'overlap'
    and still leave room for a new piece.
    """
    first = 0
    while first < len(pieces):
        start = pieces[first][0]
        last = first
        while last + 1 < len(pieces) and pieces[last + 1][1] - start <= size:
            last += 1
        end = pieces[last][1]
        yield start, end
        if last + 1 == len(pieces):
            return
        following_end = pieces[last + 1][1]
        repeated = [
            index
            for index in range(first + 1, last + 1)
            if end - pieces[index][0] <= overlap
            and following_end - pieces[index][0] <= size
        ]
        first = min(repeated, default=last + 1)


@dataclass(frozen=True, slots=True)
class Configuration:
    """A strategy with a size. The overlap is always 10 % of the size."""

    strategy: str
    size: int
    cut: Callable[[str, int, int], Iterator[Span]]

    @property
    def id(self) -> str:
        return f"{self.strategy}-{self.size}"

    @property
    def overlap(self) -> int:
        return self.size // 10

    def chunk(self, text: str) -> list[Chunk]:
        chunks = []
        for start, end in self.cut(text, self.size, self.overlap):
            content = text[start:end]
            start += len(content) - len(content.lstrip())
            if content := content.strip():
                chunks.append(Chunk(start, start + len(content), content))
        return chunks


CONFIGURATIONS = {
    configuration.id: configuration
    for configuration in (
        *(Configuration("fixed", size, fixed_size) for size in (256, 512, 1024)),
        *(Configuration("sentence", size, by_sentence) for size in (256, 512, 1024)),
        *(Configuration("recursive", size, recursive) for size in (256, 512)),
    )
}
PRODUCTION = CONFIGURATIONS["recursive-512"]
