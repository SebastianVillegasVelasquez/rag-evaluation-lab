"""The two local models. They are loaded once, the first time they are needed."""

from collections.abc import Sequence
from functools import cached_property
from typing import TYPE_CHECKING

import numpy as np

if TYPE_CHECKING:
    from sentence_transformers import CrossEncoder, SentenceTransformer

DIMENSIONS = 384
# The embedding model was trained with this text before the questions only.
QUESTION_PREFIX = "Represent this sentence for searching relevant passages: "


class Embedder:
    def __init__(self, name: str) -> None:
        self.name = name

    @cached_property
    def _model(self) -> "SentenceTransformer":
        from sentence_transformers import SentenceTransformer

        return SentenceTransformer(self.name)

    def passages(self, texts: Sequence[str]) -> np.ndarray:
        return self._model.encode(list(texts), normalize_embeddings=True)

    def question(self, text: str) -> np.ndarray:
        return self._model.encode(QUESTION_PREFIX + text, normalize_embeddings=True)


class Reranker:
    def __init__(self, name: str) -> None:
        self.name = name

    @cached_property
    def _model(self) -> "CrossEncoder":
        from sentence_transformers import CrossEncoder

        return CrossEncoder(self.name)

    def scores(self, question: str, texts: Sequence[str]) -> list[float]:
        if not texts:
            return []
        pairs = [(question, text) for text in texts]
        return [float(score) for score in self._model.predict(pairs)]
