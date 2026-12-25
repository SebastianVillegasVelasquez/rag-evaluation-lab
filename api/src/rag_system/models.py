"""The two local models: one compares meanings and the other judges relevance."""

from collections.abc import Sequence

import numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer

EMBEDDING_DIMENSIONS = 384


class Embedder:
    """Turns texts into vectors.

    The E5 models were trained with a prefix that tells passages from questions.
    """

    def __init__(self, name: str) -> None:
        self.name = name
        self._model = SentenceTransformer(name)

    @property
    def max_tokens(self) -> int:
        """The model ignores what comes after them."""
        return self._model.max_seq_length

    def count_tokens(self, texts: Sequence[str]) -> list[int]:
        encoded = self._model.tokenizer(self._as_passages(texts), verbose=False)
        return [len(tokens) for tokens in encoded["input_ids"]]

    def embed_passages(self, texts: Sequence[str]) -> np.ndarray:
        return self._model.encode(self._as_passages(texts), normalize_embeddings=True)

    def embed_question(self, question: str) -> np.ndarray:
        return self._model.encode(f"query: {question}", normalize_embeddings=True)

    @staticmethod
    def _as_passages(texts: Sequence[str]) -> list[str]:
        return [f"passage: {text}" for text in texts]


class Reranker:
    """Reads a question and a text together, and scores how relevant the text is."""

    def __init__(self, name: str) -> None:
        self._model = CrossEncoder(name)

    def score(self, question: str, texts: Sequence[str]) -> np.ndarray:
        return self._model.predict([(question, text) for text in texts])
