"""Application settings loaded from environment variables.

One place for every path, env var, and runtime switch.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


# backend/app/core/settings.py -> parents[3] is the project root.
PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Backend runtime settings."""

    APP_ENV: str = "development"
    LOG_LEVEL: str = "info"
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # Stored as a comma-separated string so pydantic-settings does not try
    # to JSON-parse the env value (which breaks on plain strings like
    # "http://a,http://b"). Use the `allowed_origins_list` property to
    # get the parsed list.
    ALLOWED_ORIGINS: str = "http://localhost:3000,http://127.0.0.1:3000"

    DATA_DIR: Path = PROJECT_ROOT / "data"
    MODELS_DIR: Path = PROJECT_ROOT / "models"

    ACTIVE_MODEL_NAME: str = "granite-electricity-finetuned"
    ACTIVE_REGION: str = "columbus"

    # PostgreSQL / Supabase (optional). Empty DATABASE_URL means the
    # backend runs without a database (forecasts still work off CSV, but
    # auth, history persistence, and analytics are disabled).
    #
    # DATABASE_URL is a libpq-style URI. Supabase gives you one under
    # Project Settings > Database > Connection string. Prefer the
    # "Transaction" pooler on port 6543 for serverless / web backends;
    # it works with asyncpg when statement_cache_size=0 (we set that in
    # backend/app/db/postgres.py).
    DATABASE_URL: str = ""

    # ---- Auth ----
    # Empty secret -> auth endpoints return 503.
    # Non-empty secret must be at least 32 characters.
    JWT_ACCESS_SECRET: str = ""
    JWT_REFRESH_SECRET: str = ""
    ACCESS_TOKEN_TTL_SECONDS: int = 900       # 15 minutes
    REFRESH_TOKEN_TTL_SECONDS: int = 604800   # 7 days
    # Password-reset email links expire in 15 minutes by default
    # (guide section 6 favours a short window).
    RESET_TOKEN_TTL_SECONDS: int = 900
    # Email-verification links are longer-lived since users may not
    # check their inbox immediately after signing up.
    VERIFY_EMAIL_TOKEN_TTL_SECONDS: int = 86400  # 24 hours
    COOKIE_SECURE: bool = False               # True in production (HTTPS)
    COOKIE_DOMAIN: str = ""                   # "" = no Domain attr set

    # On cramped hosts (Render free tier: 512 MB RAM) the TTM model
    # weights will not fit in memory. Set SKIP_MODEL_LOAD=true to boot
    # the backend without warming the model; /forecast then returns 503
    # but auth, analytics, admin, and reports keep working.
    SKIP_MODEL_LOAD: bool = False

    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    @field_validator("JWT_ACCESS_SECRET", "JWT_REFRESH_SECRET")
    @classmethod
    def _secret_min_length(cls, v: str) -> str:
        if v and len(v) < 32:
            raise ValueError("JWT secrets must be at least 32 characters.")
        return v

    @property
    def allowed_origins_list(self) -> list[str]:
        """Parse ALLOWED_ORIGINS into a list, trimming empties."""
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def active_model_path(self) -> Path:
        return self.MODELS_DIR / self.ACTIVE_MODEL_NAME

    @property
    def active_region_history_csv(self) -> Path:
        return self.DATA_DIR / "processed" / f"{self.ACTIVE_REGION}_cleaned.csv"

    @property
    def live_history_csv(self) -> Path:
        return self.DATA_DIR / "live" / "demand_history.csv"

    @property
    def weather_climatology_csv(self) -> Path:
        return (
            self.DATA_DIR
            / "processed"
            / "weather_climatology"
            / "historical_weather_profile.csv"
        )

    @property
    def jwt_enabled(self) -> bool:
        return bool(self.JWT_ACCESS_SECRET) and bool(self.JWT_REFRESH_SECRET)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the cached Settings instance for this process."""
    return Settings()