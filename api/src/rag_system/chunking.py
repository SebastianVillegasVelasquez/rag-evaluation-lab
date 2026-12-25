"""The eight ways of cutting the documents that are compared."""

from dataclasses import dataclass

from langchain_text_splitters import (
    CharacterTextSplitter,
    RecursiveCharacterTextSplitter,
    TextSplitter,
)

from rag_system.documents import Document

SENTENCE_SEPARATORS = ["\n\n", "\n", ". ", "? ", "! ", " ", ""]


@dataclass(frozen=True, slots=True)
class Chunk:
    """A piece of a document, and where it starts in the original text."""

    document_id: str
    start: int
    text: str

    @property
    def end(self) -> int:
        return self.start + len(self.text)


@dataclass(frozen=True, slots=True)
class Configuration:
    strategy: str
    size: int
    overlap: int
    splitter: TextSplitter

    @property
    def id(self) -> str:
        return f"{self.strategy}-{self.size}-{self.overlap}"

    def split(self, document: Document) -> list[Chunk]:
        pieces = self.splitter.create_documents([document.text])
        return [
            Chunk(document.id, piece.metadata["start_index"], piece.page_content)
            for piece in pieces
        ]


def simple(size: int, overlap: int) -> Configuration:
    """Groups paragraphs. One longer than 'size' is left whole."""
    splitter = CharacterTextSplitter(
        separator="\n\n", chunk_size=size, chunk_overlap=overlap, add_start_index=True
    )
    return Configuration("simple", size, overlap, splitter)


def sentence(size: int, overlap: int) -> Configuration:
    """Tries to end every chunk where a paragraph, a line or a sentence ends."""
    splitter = RecursiveCharacterTextSplitter(
        separators=SENTENCE_SEPARATORS,
        chunk_size=size,
        chunk_overlap=overlap,
        add_start_index=True,
    )
    return Configuration("sentence", size, overlap, splitter)


def recursive(size: int, overlap: int) -> Configuration:
    """Tries to end every chunk where a paragraph, a line or a word ends."""
    splitter = RecursiveCharacterTextSplitter(
        chunk_size=size, chunk_overlap=overlap, add_start_index=True
    )
    return Configuration("recursive", size, overlap, splitter)


PRODUCTION = recursive(size=256, overlap=20)

CONFIGURATIONS = {
    configuration.id: configuration
    for configuration in (
        PRODUCTION,
        simple(size=512, overlap=30),
        simple(size=512, overlap=50),
        simple(size=512, overlap=70),
        sentence(size=512, overlap=30),
        sentence(size=512, overlap=50),
        sentence(size=512, overlap=70),
        recursive(size=4000, overlap=200),
    )
}
