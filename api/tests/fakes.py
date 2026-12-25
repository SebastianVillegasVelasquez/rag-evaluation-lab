"""Stand-ins for the models, which are slow or cost money."""

from types import SimpleNamespace

import numpy as np

from rag_system.chunking import Chunk
from rag_system.models import EMBEDDING_DIMENSIONS
from rag_system.retrieval import RankedChunk


class FakeRetriever:
    def __init__(self, *texts):
        self.ranked = [RankedChunk(Chunk("a.md", 0, text), 0.9) for text in texts]

    async def search(self, question):
        return [chunk for chunk, _ in self.ranked]

    async def rerank(self, question, chunks):
        return self.ranked


class FakeLanguageModel:
    """Imitates the client of Groq. An exception among the pieces is raised."""

    def __init__(self, *pieces):
        self.pieces = pieces
        self.chat = SimpleNamespace(completions=self)

    async def create(self, model, messages, stream):
        self.prompt = messages[-1]["content"]
        return self._stream()

    async def _stream(self):
        for piece in self.pieces:
            if isinstance(piece, Exception):
                raise piece
            delta = SimpleNamespace(content=piece)
            yield SimpleNamespace(choices=[SimpleNamespace(delta=delta)])
        yield SimpleNamespace(choices=[])


class FakeEmbedder:
    """Texts about cats point one way, and the rest point another way."""

    name = "fake"
    max_tokens = 40

    def __init__(self):
        self.embedded_texts = []

    def count_tokens(self, texts):
        return [len(text.split()) for text in texts]

    def embed_passages(self, texts):
        self.embedded_texts += texts
        return np.array([self.embed_question(text) for text in texts])

    def embed_question(self, question):
        return np.eye(EMBEDDING_DIMENSIONS)[0 if "cats" in question else 1]
