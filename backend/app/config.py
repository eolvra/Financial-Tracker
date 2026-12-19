"""Application configuration, read from environment variables (or a .env file).

Nothing secret is hard-coded here: API keys come from the environment only.
"""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=(".env", "../.env"), extra="ignore")

    # Database
    database_url: str = "postgresql+psycopg://fip:fip@localhost:5432/fip"

    # Data source API keys (all free). Leave blank until you have them.
    fred_api_key: str = ""
    bls_api_key: str = ""
    bea_api_key: str = ""
    census_api_key: str = ""

    # HTTP behaviour for connectors
    http_timeout_seconds: float = 30.0
    http_max_retries: int = 3

    # Scheduler (worker process)
    scheduler_timezone: str = "America/New_York"
    # Cron-style hours (24h) at which the daily refresh runs, comma separated.
    refresh_hours: str = "7,17"
    # Day of week for the weekly ALFRED vintage sync (mon..sun).
    vintage_sync_day: str = "sun"

    # Protects POST /admin/* endpoints. Empty = admin endpoints disabled.
    admin_token: str = ""

    # CORS origins for the API (comma separated). The frontend normally
    # proxies /api through Next.js, so this is only needed for direct access.
    cors_origins: str = "http://localhost:3000"

    log_level: str = "INFO"


@lru_cache
def get_settings() -> Settings:
    return Settings()
