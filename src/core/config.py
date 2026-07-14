"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Strongly-typed application settings sourced from the environment / .env."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # Application
    app_name: str = "ai-chatbot-python"
    environment: str = "development"
    debug: bool = True
    log_level: str = "INFO"
    api_v1_prefix: str = "/api/v1"
    host: str = "0.0.0.0"
    port: int = 8000

    # Security
    secret_key: str = "change-me"
    api_key_header: str = "X-API-Key"

    # Database
    database_url: str = "postgresql+asyncpg://chatbot:chatbot@localhost:5432/chatbot"
    db_pool_size: int = 10
    db_max_overflow: int = 20
    db_echo: bool = False

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    session_ttl_seconds: int = 3600

    # Rate limiting
    rate_limit_requests: int = 60
    rate_limit_window_seconds: int = 60

    # LLM providers
    openai_api_key: str | None = None
    anthropic_api_key: str | None = None
    google_api_key: str | None = None

    openai_default_model: str = "gpt-4o"
    anthropic_default_model: str = "claude-sonnet-4-20250514"
    gemini_default_model: str = "gemini-2.5-flash"

    provider_fallback_order: list[str] = Field(
        default_factory=lambda: ["anthropic", "openai", "gemini"]
    )

    # Context management
    max_context_tokens: int = 120_000
    max_output_tokens: int = 4096

    # Uploads
    max_upload_bytes: int = 10 * 1024 * 1024
    upload_dir: str = "./uploads"

    @field_validator("provider_fallback_order", mode="before")
    @classmethod
    def _split_providers(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @property
    def is_production(self) -> bool:
        return self.environment.lower() == "production"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance (single source of truth)."""

    return Settings()


settings = get_settings()
