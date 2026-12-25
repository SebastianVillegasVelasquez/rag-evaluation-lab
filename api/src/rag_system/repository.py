"""The chunks in PostgreSQL. Every configuration has its own table."""

from collections.abc import Collection, Sequence
from dataclasses import dataclass

import numpy as np
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column,
    Integer,
    Table,
    Text,
    delete,
    exists,
    func,
    insert,
    select,
)
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.chunking import CONFIGURATIONS, Chunk
from rag_system.database import metadata
from rag_system.models import EMBEDDING_DIMENSIONS


def _chunk_table(configuration_id: str) -> Table:
    return Table(
        f"chunks_{configuration_id.replace('-', '_')}",
        metadata,
        Column("document_id", Text, primary_key=True),
        Column("start", Integer, primary_key=True),
        Column("text", Text, nullable=False),
        Column("embedding", Vector(EMBEDDING_DIMENSIONS), nullable=False),
        Column("embedding_model", Text, nullable=False),
    )


CHUNK_TABLES = {id: _chunk_table(id) for id in CONFIGURATIONS}


@dataclass(frozen=True, slots=True)
class ChunkCounts:
    total: int
    # Every copy after the first one.
    repeated: int
    orphan: int
    other_model: int


class ChunkRepository:
    """Stores and searches the chunks of one configuration."""

    def __init__(self, engine: AsyncEngine, configuration_id: str) -> None:
        self._engine = engine
        self._table = CHUNK_TABLES[configuration_id]

    async def document_ids(self) -> set[str]:
        query = select(self._table.c.document_id).distinct()
        async with self._engine.connect() as connection:
            return set(await connection.scalars(query))

    async def has_document(self, document_id: str) -> bool:
        query = select(exists().where(self._table.c.document_id == document_id))
        async with self._engine.connect() as connection:
            return await connection.scalar(query)

    async def count_chunks(
        self, document_ids: Collection[str], embedding_model: str
    ) -> ChunkCounts:
        """Counts the chunks that belong to no document, or to another model."""
        columns = self._table.c
        query = select(
            func.count(),
            func.count() - func.count(columns.text.distinct()),
            func.count().filter(columns.document_id.not_in(document_ids)),
            func.count().filter(columns.embedding_model != embedding_model),
        )
        async with self._engine.connect() as connection:
            return ChunkCounts(*(await connection.execute(query)).one())

    async def load_chunks(self, document_id: str, embedding_model: str) -> list[Chunk]:
        """Returns the chunks of a document that were embedded with a model."""
        table = self._table
        query = (
            select(table.c.document_id, table.c.start, table.c.text)
            .where(table.c.document_id == document_id)
            .where(table.c.embedding_model == embedding_model)
            .order_by(table.c.start)
        )
        async with self._engine.connect() as connection:
            return [Chunk(*row) for row in await connection.execute(query)]

    async def replace_document(
        self,
        document_id: str,
        chunks: Sequence[Chunk],
        embeddings: np.ndarray,
        embedding_model: str,
    ) -> None:
        """Writes a document completely or, if something fails, not at all."""
        rows = [
            {
                "document_id": document_id,
                "start": chunk.start,
                "text": chunk.text,
                "embedding": embedding,
                "embedding_model": embedding_model,
            }
            for chunk, embedding in zip(chunks, embeddings, strict=True)
        ]
        async with self._engine.begin() as connection:
            await connection.execute(self._delete(document_id))
            if rows:
                await connection.execute(insert(self._table), rows)

    async def delete_document(self, document_id: str) -> None:
        async with self._engine.begin() as connection:
            await connection.execute(self._delete(document_id))

    async def search(self, embedding: np.ndarray, limit: int) -> list[Chunk]:
        """Finds the chunks closest to a vector, the best one first."""
        table = self._table
        query = (
            select(table.c.document_id, table.c.start, table.c.text)
            .order_by(table.c.embedding.cosine_distance(embedding))
            .limit(limit)
        )
        async with self._engine.connect() as connection:
            return [Chunk(*row) for row in await connection.execute(query)]

    async def count_shared_texts(
        self, texts: Collection[str], minimum: float, limit: int
    ) -> dict[str, int]:
        """Counts how many of the texts each document has, most of them first."""
        table = self._table
        shared = func.count(table.c.text.distinct())
        query = (
            select(table.c.document_id, shared)
            .where(table.c.text.in_(texts))
            .group_by(table.c.document_id)
            .having(shared >= minimum)
            .order_by(shared.desc())
            .limit(limit)
        )
        async with self._engine.connect() as connection:
            return {id: count for id, count in await connection.execute(query)}

    def _delete(self, document_id: str):
        return delete(self._table).where(self._table.c.document_id == document_id)
