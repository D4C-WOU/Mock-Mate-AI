from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"
DEV_JWT_PLACEHOLDER = "development-only-change-this-secret-before-deploying"


class Settings(BaseSettings):
    app_name: str = "MockMate AI"
    app_env: str = "development"
    database_url: str | None = None
    test_database_url: str | None = None
    db_echo: bool = False
    jwt_secret_key: str = DEV_JWT_PLACEHOLDER
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 30
    auth_cookie_name: str = "mockmate_access_token"
    auth_cookie_secure: bool = False
    auth_cookie_samesite: Literal["lax", "strict", "none"] = "lax"
    auth_cookie_domain: str | None = None
    upload_storage_dir: str = "storage"
    max_resume_size_bytes: int = 5 * 1024 * 1024
    frontend_origins: str = "http://localhost:3000"
    log_level: str = "INFO"

    # LLM provider settings (backend-only; never hardcode API keys or model IDs).
    llm_provider: str = "gemini"
    gemini_api_key: str | None = None
    gemini_model: str | None = None
    llm_timeout_seconds: float = 30.0
    llm_max_retries: int = 2
    llm_input_price_per_1m_tokens: float | None = None
    llm_output_price_per_1m_tokens: float | None = None
    # Optional embedding pricing (USD per 1M tokens). Leave blank to skip embedding cost estimation.
    embedding_price_per_1m_tokens: float | None = None

    # Embedding provider settings (Phase 5). Decoupled from the chat LLM provider.
    embedding_provider: str = "gemini"
    gemini_embedding_model: str = "gemini-embedding-001"
    embedding_dimension: int = 768
    embedding_timeout_seconds: float = 30.0
    embedding_max_retries: int = 2

    # Document chunking settings (Phase 5).
    chunk_max_tokens: int = 800
    chunk_overlap_tokens: int = 120

    # Retrieval settings (Phase 5).
    retrieval_top_k: int = 6
    retrieval_similarity_threshold: float = 0.30

    # Context assembly budget (Phase 5).
    context_budget_tokens: int = 4000

    # Adaptive interview limits
    interview_default_max_questions: int = 5
    interview_min_questions_to_complete: int = 2
    interview_max_follow_ups_per_topic: int = 2

    openrouter_api_key: str | None = None
    openrouter_model: str = "openai/gpt-4o-mini"

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def storage_root(self) -> Path:
        path = Path(self.upload_storage_dir)
        if not path.is_absolute():
            path = BACKEND_DIR / path
        return path.resolve()

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]

    def get_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError(
                "DATABASE_URL is not configured. Set it in the environment or backend/.env."
            )
        return self.database_url

    def get_jwt_secret_key(self) -> str:
        env = self.app_env.lower()
        if env not in {"development", "test"} and (
            not self.jwt_secret_key
            or self.jwt_secret_key == DEV_JWT_PLACEHOLDER
            or len(self.jwt_secret_key) < 32
        ):
            raise RuntimeError(
                "JWT_SECRET_KEY must be set to a random value of at least 32 characters "
                "outside development/test environments."
            )
        return self.jwt_secret_key


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
