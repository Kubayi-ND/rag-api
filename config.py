"""Environment-driven configuration for the Company Knowledge Base API.

All values can be overridden via environment variables or a local `.env` file.
See `.env.example` for the full list of supported settings.
"""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).parent


class Settings(BaseSettings):
    """Application settings loaded from the environment."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Application ---
    app_name: str = "Company Knowledge Base API"
    app_version: str = "2.0.0"
    environment: str = "development"  # development | production

    # --- API server ---
    api_host: str = "0.0.0.0"
    api_port: int = 8000

    # Comma-separated list of allowed CORS origins.
    cors_origins: str = (
        "http://localhost:3000,http://localhost:3001,"
        "http://127.0.0.1:3000,http://localhost:5173,http://localhost:8080"
    )

    # Optional API key. When set, mutating and query endpoints require the
    # `X-API-Key` header. Leave empty to disable auth (development only).
    api_key: str = ""

    # --- Ollama (LLM + embeddings) ---
    ollama_base_url: str = "http://localhost:11434"
    embedding_model: str = "nomic-embed-text"
    llm_model: str = "qwen2.5:0.5b"

    # --- Vector store (ChromaDB) ---
    chroma_db_path: str = str(PROJECT_ROOT / "chroma_db")
    collection_name: str = "company_knowledge"

    # --- Retrieval / RAG ---
    top_k_results: int = 5
    max_context_length: int = 6000  # max characters of context sent to the LLM
    relevance_threshold: float = 0.35  # min relevance (0-1) to treat as a KB hit

    # --- Chunking ---
    chunk_size: int = 1000  # target characters per chunk
    chunk_overlap: int = 150  # characters of overlap between chunks
    max_upload_mb: int = 25  # reject uploads larger than this

    # --- Assistant behaviour ---
    assistant_role: str = (
        "You are a company knowledge assistant. You help employees find accurate "
        "information from the organization's internal documentation, policies, and "
        "knowledge base. Answer ONLY using the provided company documents. Always be "
        "concise, factual, and cite the sources you used. If the documents do not "
        "contain the answer, say so plainly instead of guessing."
    )

    @property
    def cors_origin_list(self) -> list[str]:
        """CORS origins parsed into a list."""
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def auth_enabled(self) -> bool:
        return bool(self.api_key.strip())


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()


settings = get_settings()
