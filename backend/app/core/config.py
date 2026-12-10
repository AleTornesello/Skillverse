"""Application settings, read from environment variables (and an optional `.env` file)."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Skillverse"
    log_level: str = "INFO"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "skillverse"

    # Directory holding the built web app (`frontend/dist`). When unset, the API does not
    # serve the web app; in development the Vite dev server serves it instead.
    web_dist_dir: Path | None = None


@lru_cache
def get_settings() -> Settings:
    return Settings()
