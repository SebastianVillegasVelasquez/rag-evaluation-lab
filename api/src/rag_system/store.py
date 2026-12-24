from collections.abc import Iterator, Sequence
from contextlib import contextmanager
from dataclasses import dataclass
from importlib.resources import files

import numpy as np
import psycopg
from pgvector.psycopg import register_vector

from rag_system.chunking import Chunk


@dataclass(frozen=True, slots=True)
class FoundChunk:
    document: str
    start: int
    end: int
    text: str
    # Cosine similarity after the search, relevance after reranking.
    score: float


class Store:
    """The chunks of every configuration, in PostgreSQL."""

    def __init__(self, connection: psycopg.Connection) -> None:
        self._connection = connection

    @classmethod
    @contextmanager
    def open(cls, url: str) -> Iterator["Store"]:
        with psycopg.connect(url, autocommit=True) as connection:
            schema = files("rag_system").joinpath("schema.sql").read_bytes()
            connection.execute(schema)
            register_vector(connection)
            yield cls(connection)

    def fingerprints(self, configuration: str) -> dict[str, str]:
        rows = self._connection.execute(
            "SELECT document, fingerprint FROM indexed_documents"
            " WHERE configuration = %s",
            (configuration,),
        )
        return dict(rows.fetchall())

    def replace_document(
        self,
        configuration: str,
        document: str,
        fingerprint: str,
        chunks: Sequence[Chunk],
        embeddings: np.ndarray,
    ) -> None:
        """Writes a document completely or not at all."""
        with self._connection.transaction(), self._connection.cursor() as cursor:
            self.delete_document(configuration, document)
            cursor.execute(
                "INSERT INTO indexed_documents (configuration, document, fingerprint)"
                " VALUES (%s, %s, %s)",
                (configuration, document, fingerprint),
            )
            cursor.executemany(
                "INSERT INTO chunks VALUES (%s, %s, %s, %s, %s, %s)",
                [
                    (configuration, document, chunk.start, chunk.end, chunk.text, row)
                    for chunk, row in zip(chunks, embeddings, strict=True)
                ],
            )

    def delete_document(self, configuration: str, document: str) -> None:
        self._connection.execute(
            "DELETE FROM indexed_documents WHERE configuration = %s AND document = %s",
            (configuration, document),
        )

    def search(
        self, configuration: str, embedding: np.ndarray, limit: int
    ) -> list[FoundChunk]:
        """Finds the closest chunks, the best one first."""
        rows = self._connection.execute(
            "SELECT document, start_index, end_index, content,"
            " 1 - (embedding <=> %(embedding)s) FROM chunks"
            " WHERE configuration = %(configuration)s"
            " ORDER BY embedding <=> %(embedding)s, document, start_index"
            " LIMIT %(limit)s",
            {
                "embedding": embedding,
                "configuration": configuration,
                "limit": limit,
            },
        )
        return [FoundChunk(*row) for row in rows]
