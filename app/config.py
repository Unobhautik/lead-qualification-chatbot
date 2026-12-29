"""All configuration comes from environment variables (and an optional .env file)."""
import os
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parent.parent

OFFICE_PHONE = "020 7946 0100"
NEW_BUILD_MIN_BUDGET = 1_000_000
MAX_MATCHES = 5


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / ".env", extra="ignore")

    # LLM. "none" runs the bot with the rule based fallback NLU only (no API calls).
    llm_provider: str = "groq"
    llm_model: str = "llama-3.3-70b-versatile"
    llm_api_key: str | None = None
    llm_base_url: str | None = None
    llm_temperature: float = 0.0
    llm_timeout_s: float = 30.0
    llm_max_retries: int = 2

    # Embeddings for the FAQ vector store. "fastembed" is a local ONNX model (free, no key).
    embedding_provider: str = "fastembed"
    embedding_model: str = "BAAI/bge-small-en-v1.5"
    embedding_api_key: str | None = None

    data_dir: Path = ROOT / "data"
    # writable folder for SQLite and the local vector store (/tmp on serverless hosts)
    storage_dir: Path = Path("/tmp/leadbot") if os.environ.get("VERCEL") else ROOT / ".storage"
    # embedding model files; the Vercel build downloads them into ROOT/.models so cold starts skip it
    model_dir: Path = ROOT / ".models" if (ROOT / ".models").exists() else (
        Path("/tmp/leadbot/models") if os.environ.get("VERCEL") else ROOT / ".storage" / "models")

    # Postgres (e.g. Neon free tier). When set, conversations, leads and FAQ vectors live there.
    # When unset, everything runs locally with SQLite and Chroma, no setup needed.
    database_url: str | None = None
    vector_store: str = "auto"  # auto | pgvector | chroma | memory
    faq_min_score: float = 0.60  # cosine similarity below this means "not in our data"
    faq_offline_min_score: float = 0.63  # stricter, used when answering without an LLM

    # Optional tracing (Langfuse free tier or self hosted). Off unless keys are set.
    langfuse_public_key: str | None = None
    langfuse_secret_key: str | None = None
    langfuse_host: str | None = None

    max_message_chars: int = 1000


@lru_cache
def get_settings() -> Settings:
    return Settings()
