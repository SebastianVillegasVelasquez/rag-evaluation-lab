from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).parents[3]


class Settings(BaseSettings):
    """Read from the environment, with the prefix RAG_."""

    model_config = SettingsConfigDict(env_prefix="RAG_")

    database_url: str = "postgresql://rag:rag@127.0.0.1:5442/rag"
    corpus_dir: Path = ROOT / "corpus" / "postgresql"
    golden_set: Path = ROOT / "eval" / "golden_set.toml"

    embedding_model: str = "BAAI/bge-small-en-v1.5"
    reranker_model: str = "cross-encoder/ms-marco-MiniLM-L6-v2"
    # Chunks found by the search, and those kept after reranking them.
    candidates: int = 20
    kept: int = 3
