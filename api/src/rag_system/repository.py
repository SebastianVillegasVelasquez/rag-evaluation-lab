"""The chunks in PostgreSQL. Every configuration has its own table."""

from collections.abc import Sequence

import numpy as np
from pgvector.sqlalchemy import Vector
from sqlalchemy import (
    Column,
    Integer,
    MetaData,
    Table,
    Text,
    delete,
    insert,
    select,
    text,
)
from sqlalchemy.ext.asyncio import AsyncEngine

from rag_system.chunking import CONFIGURATIONS, Chunk
from rag_system.models import EMBEDDING_DIMENSIONS

metadata = MetaData()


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


async def create_tables(engine: AsyncEngine) -> None:
    async with engine.begin() as connection:
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await connection.run_sync(metadata.create_all)


class ChunkRepository:
    """Stores and searches the chunks of one configuration."""

    def __init__(self, engine: AsyncEngine, configuration_id: str) -> None:
        self._engine = engine
        self._table = CHUNK_TABLES[configuration_id]

    async def document_ids(self) -> set[str]:
        query = select(self._table.c.document_id).distinct()
        async with self._engine.connect() as connection:
            return set(await connection.scalars(query))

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

    def _delete(self, document_id: str):
        return delete(self._table).where(self._table.c.document_id == document_id)
