import os
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Krikbuzz Live"
    environment: str = "development"
    database_url: str = os.getenv(
        "DATABASE_URL",
        "sqlite+aiosqlite:///./krikbuzz.db",
    )
    redis_url: str = os.getenv("REDIS_URL", "redis://localhost:6379/0")
    jwt_secret: str = os.getenv("JWT_SECRET", "krikbuzz-dev-secret-key-change-me")
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 1440
    demo_tick_seconds: float = 3.0

    gemini_api_key: str = ""
    groq_api_key: str = ""
    openrouter_api_key: str = ""
    ai_provider: str = "gemini"
    ai_model: str = "gemini-2.0-flash"

    cricapi_key: str = ""
    live_match_external_id: str = ""
    ipl_series_id: str = ""
    live_feed_poll_seconds: float = 10.0
    live_feed_cache_ttl_seconds: int = 30
    live_feed_stale_seconds: int = 120

    cors_origins: str = "*"


@lru_cache
def get_settings() -> Settings:
    return Settings()
