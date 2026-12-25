from pathlib import Path

from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).parents[3]


class Settings(BaseSettings):
    """Read from the environment or from the .env file, with the prefix RAG_."""

    model_config = SettingsConfigDict(
        env_prefix="RAG_", env_file=ROOT / ".env", extra="ignore"
    )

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


class AnswerSettings(Settings):
    """What is needed besides to write answers with a language model."""

    llm_key: SecretStr
    llm_model: str
    llm_timeout_seconds: float = 360


class ApiSettings(AnswerSettings):
    # Address of the web interface, which calls the API from the browser.
    allowed_origin: str = "http://localhost:5173"
    # Protects what changes the index. Without a key, nobody can do it.
    operator_key: SecretStr = SecretStr("")
    # The documents that the operator tries before indexing them.
    drafts_dir: Path = ROOT / ".drafts"
