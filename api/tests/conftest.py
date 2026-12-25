import pytest
from sqlalchemy import make_url, text
from sqlalchemy.ext.asyncio import create_async_engine

from rag_system import (  # noqa: F401, they define the tables
    evaluation_store,
    job_documents,
    job_store,
    query_log,
    repository,
)
from rag_system.database import create_tables
from rag_system.settings import Settings


@pytest.fixture
async def engine():
    """A real PostgreSQL, with an empty database for every test."""
    url = make_url(Settings().database_url)
    server = create_async_engine(url, isolation_level="AUTOCOMMIT")
    async with server.connect() as connection:
        await connection.execute(text("DROP DATABASE IF EXISTS rag_test"))
        await connection.execute(text("CREATE DATABASE rag_test"))
        engine = create_async_engine(url.set(database="rag_test"))
        await create_tables(engine)
        yield engine
        await engine.dispose()
        await connection.execute(text("DROP DATABASE rag_test"))
    await server.dispose()
