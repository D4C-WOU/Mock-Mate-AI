from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
ENV_FILE = BACKEND_DIR / ".env"


class Settings(BaseSettings):
    app_name: str = "MockMate AI"
    app_env: str = "development"
    database_url: str | None = None
    test_database_url: str | None = None
    db_echo: bool = False
    jwt_secret_key: str = "development-only-change-this-secret-before-deploying"
    access_token_expire_minutes: int = 30
    frontend_origins: str = "http://localhost:3000"
    openrouter_api_key: str | None = None
    openrouter_model: str = "openai/gpt-4o-mini"

    model_config = SettingsConfigDict(
        env_file=ENV_FILE,
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.frontend_origins.split(",") if origin.strip()]

    def get_database_url(self) -> str:
        if not self.database_url:
            raise RuntimeError(
                "DATABASE_URL is not configured. Set it in the environment or backend/.env."
            )
        return self.database_url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
