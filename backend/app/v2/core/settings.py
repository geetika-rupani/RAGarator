"""Environment-based settings for V2.

Values come from environment variables (or backend/.env). Nothing secret is
hardcoded; later milestones add provider API keys here as SecretStr fields.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[3]


class V2Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # SQLite file next to the backend by default; set DATABASE_URL to a
    # postgresql+psycopg:// URL (for example Neon) in deployment.
    database_url: str = ""
    # Echo SQL statements to the log. Useful when learning, noisy otherwise.
    database_echo: bool = False

    log_level: str = "INFO"
    # JSON logs for machines (deployment); plain text is easier to read locally.
    log_json: bool = True


DEFAULT_DATABASE_URL = f"sqlite:///{BACKEND_DIR / 'ragarator_v2.db'}"


@lru_cache
def get_settings() -> V2Settings:
    settings = V2Settings()
    if not settings.database_url:
        # An empty DATABASE_URL (as in .env.example) means "use the default".
        settings.database_url = DEFAULT_DATABASE_URL
    return settings
