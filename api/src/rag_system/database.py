from sqlalchemy import MetaData, text
from sqlalchemy.ext.asyncio import AsyncEngine

metadata = MetaData()


async def create_tables(engine: AsyncEngine) -> None:
    """Creates the tables of the imported modules that do not exist yet."""
    async with engine.begin() as connection:
        await connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        await connection.run_sync(metadata.create_all)
