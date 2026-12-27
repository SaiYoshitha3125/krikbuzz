import os
from functools import lru_cache
from pydantic import field_validator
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
    ai_daily_call_cap: int = 500

    cricapi_key: str = ""
    live_match_external_id: str = ""
    ipl_series_id: str = ""
    live_feed_poll_seconds: float = 10.0
    live_feed_cache_ttl_seconds: int = 30
    live_feed_stale_seconds: int = 120

    cors_origins: str = "*"

    @field_validator("database_url", mode="before")
    @classmethod
    def normalize_postgres_url(cls, value: str) -> str:
        v = (value or "").strip()
        if v.startswith("postgres://"):
            return "postgresql+asyncpg://" + v[len("postgres://"):]
        if v.startswith("postgresql://") and "+asyncpg" not in v:
            return "postgresql+asyncpg://" + v[len("postgresql://"):]
        return v

    def validate_production(self) -> None:
        if self.environment.lower() != "production":
            return
        if self.database_url.startswith("sqlite"):
            raise RuntimeError("Production environment must use PostgreSQL, not SQLite.")
        if self.jwt_secret == "krikbuzz-dev-secret-key-change-me" or len(self.jwt_secret) < 16:
            raise RuntimeError("Production JWT_SECRET must be set to a strong secret (>=16 chars).")
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        if not origins or "*" in origins:
            raise RuntimeError("Production CORS_ORIGINS must specify explicit frontend origin(s), not '*'.")


@lru_cache
def get_settings() -> Settings:
    return Settings()
