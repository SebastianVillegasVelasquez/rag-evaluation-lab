from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).parents[3]


class Settings(BaseSettings):
    """Read from the environment, with the prefix RAG_."""

    model_config = SettingsConfigDict(env_prefix="RAG_")

    database_url: str = "postgresql+asyncpg://rag:rag@127.0.0.1:5442/rag"
    corpus_dir: Path = ROOT / "corpus" / "postgresql"
    golden_set: Path = ROOT / "eval" / "golden_set.toml"

    embedding_model: str = "intfloat/multilingual-e5-small"
    reranker_model: str = "BAAI/bge-reranker-v2-m3"

    # Chunks returned by the search, and those kept after reranking them.
    search_limit: int = 5
    rerank_limit: int = 3
    # Chunks that the reranker scores below this are discarded.
    min_rerank_score: float | None = None
