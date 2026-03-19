
from typing import List, Optional
from pathlib import Path

from pydantic import (
    AnyHttpUrl,
    Field,
    SecretStr,
    TypeAdapter,
    field_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration loaded from environment and `.env` file.

    Notes:
    - No secrets are hardcoded; `OPENAI_API_KEY` is required from env/.env.
    - Validation ensures numeric bounds and sensible relationships (e.g. overlap < chunk).
    """

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8")

    # app metadata
    PROJECT_NAME: str = "FastAPI Clean Architecture"
    VERSION: str = "1.0.0"
    BACKEND_CORS_ORIGINS: List[AnyHttpUrl] = ["http://localhost:3000"]
    LOG_LEVEL: str = "INFO"
    # environment: development | staging | production
    APP_ENV: str = Field("development", description="Application environment")

    # Secrets / external integrations
    OPENAI_API_KEY: SecretStr

    # Model & embedding settings
    MODEL_NAME: str = Field("gpt-4o", description="OpenAI-like model name to use")
    EMBEDDING_MODEL: str = Field("text-embedding-3-small", description="Embedding model name")

    # Vector database / storage
    VECTOR_DB_PATH: str = Field("./vector_store", description="Filesystem path for vector DB files")

    # Websites to ingest: comma-separated in the env
    # Kept as string to avoid pydantic-settings JSON decoding for complex env values.
    WEBSITE_URLS: str = Field("", description="Comma-separated list of website URLs to ingest")

    # Chunking and retrieval
    CHUNK_SIZE: int = Field(1000, gt=0)
    CHUNK_OVERLAP: int = Field(200, ge=0)
    TOP_K: int = Field(5, gt=0, le=100)

    # Network / request
    REQUEST_TIMEOUT: float = Field(30.0, gt=0)
    # RAG / LLM limits
    MAX_CONTEXT_CHARS: int = Field(20000, gt=0, description="Maximum characters of context to include in prompt")
    MAX_RESPONSE_TOKENS: int = Field(512, gt=0, description="Maximum tokens to request from the LLM for answers")
    # Rate limiting
    RATE_LIMIT_REQUESTS_PER_MINUTE: int = Field(60, gt=0, description="Requests per minute per IP")

    # Caching for QA
    CACHE_TTL_SECONDS: int = Field(3600, gt=0, description="TTL for cached QA responses")
    CACHE_MAXSIZE: int = Field(1024, gt=0, description="Max size for QA response cache")

    # Question limits
    MAX_QUESTION_LENGTH: int = Field(1000, gt=0, description="Maximum allowed question length")

    # Convenience properties
    @property
    def OPENAI_API_KEY_STR(self) -> str:
        """Return the openai API key as a plain string (use carefully)."""
        return self.OPENAI_API_KEY.get_secret_value()

    @property
    def VECTOR_DB_DIR(self) -> Path:
        return Path(self.VECTOR_DB_PATH)

    def get_urls(self) -> List[str]:
        """Return configured website URLs as plain strings.

        Raises ValueError if no URLs configured.
        """
        raw = (self.WEBSITE_URLS or "").strip()
        if not raw:
            raise ValueError("WEBSITE_URLS is missing or empty. Provide comma-separated URLs, e.g. https://a.com,https://b.com")

        urls = [u.strip() for u in raw.split(",") if u.strip()]
        if not urls:
            raise ValueError("WEBSITE_URLS is empty after parsing. Provide at least one URL.")

        # Validate each URL using Pydantic's AnyHttpUrl adapter.
        adapter = TypeAdapter(AnyHttpUrl)
        validated: List[str] = []
        for u in urls:
            try:
                validated.append(str(adapter.validate_python(u)))
            except Exception as exc:
                raise ValueError(f"Invalid URL in WEBSITE_URLS: {u}") from exc

        return validated

    # validators
    @field_validator("CHUNK_OVERLAP")
    def _validate_overlap(cls, v: int, info):
        chunk_size = info.data.get("CHUNK_SIZE")
        if chunk_size is not None and v >= chunk_size:
            raise ValueError("CHUNK_OVERLAP must be smaller than CHUNK_SIZE")
        return v

    @field_validator("APP_ENV")
    def _validate_env(cls, v: str):
        allowed = {"development", "staging", "production"}
        if v not in allowed:
            raise ValueError(f"APP_ENV must be one of {allowed}")
        return v

settings = Settings()

# Helper to access WEBSITE_URLS as plain strings
def get_urls() -> list[str]:
    return settings.get_urls()

