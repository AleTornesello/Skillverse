"""Application settings, read from environment variables (and an optional `.env` file)."""

from functools import lru_cache
from pathlib import Path
from typing import Annotated

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "Skillverse"
    log_level: str = "INFO"

    mongodb_uri: str = "mongodb://localhost:27017"
    mongodb_db_name: str = "skillverse"

    # Apply pending migrations from `backend/migrations/` when the app starts (see
    # `app.services.migrations`). Turn off to run them by hand with `python -m app.migrate`.
    run_migrations_on_startup: bool = True

    # Directory holding the built web app (`frontend/dist`). When unset, the API does not
    # serve the web app; in development the Vite dev server serves it instead.
    web_dist_dir: Path | None = None

    # Public address of the web app (e.g. `https://skillverse.example`), used for canonical URLs,
    # link preview images and the sitemap. When unset, Vercel's production domain is used if
    # available (`VERCEL_PROJECT_PRODUCTION_URL`, set by Vercel), else the request's own host.
    public_site_url: str | None = None
    vercel_project_production_url: str | None = None

    # Shared secret for `POST /api/v1/index-jobs` (sent by Vercel schedules as a bearer token).
    # When unset, scans cannot be started over HTTP.
    cron_secret: SecretStr | None = None

    # GitHub scanner. A token is required: the code search API rejects anonymous calls.
    github_token: SecretStr | None = None
    github_api_url: str = "https://api.github.com"
    # Code search "dorks" used to discover repositories, comma separated in the environment.
    github_scan_queries: Annotated[list[str], NoDecode] = [
        "path:.claude/agents",
        "filename:SKILL.md",
        # GitHub Agentic Workflows: Markdown next to the compiled `.lock.yml` workflows.
        "path:.github/workflows extension:md",
    ]
    # Result pages (of 50) each scan reads per query, continuing where the previous scan stopped.
    github_search_max_pages: int = 2
    github_max_repositories_per_scan: int = 200
    github_max_file_bytes: int = 256 * 1024
    # Longest wait, in seconds, the scanner accepts when GitHub asks it to back off.
    github_max_backoff_seconds: float = 120.0
    # Of the 5,000 GitHub calls an hour a token allows, how many a scan leaves unspent. Downloads
    # use the same token.
    github_rate_limit_reserve: int = Field(default=500, ge=0)
    # Seconds after which a scan stops starting new repositories and ends as partial. Set it
    # below the host's time limit when the scan runs in a serverless function. Unset: no limit.
    github_scan_time_budget_seconds: float | None = None

    # Downloads of skills/agents fetch their files from GitHub at the indexed commit. A skill
    # folder with more files, or more bytes in all, than these limits is not offered as a zip.
    download_max_files: int = 100
    download_max_bytes: int = 5 * 1024 * 1024
    # Longest wait, in seconds, a download accepts when GitHub asks to back off. Downloads run
    # inside a user request, so they fail fast instead of waiting like the scanner.
    download_max_backoff_seconds: float = 0.0

    # Accounts. Sessions live in the `sessions` collection; the browser holds an opaque token in
    # an HttpOnly cookie. Turn `auth_cookie_secure` off only for plain-HTTP local development on a
    # host other than `localhost` (browsers accept Secure cookies on `http://localhost`).
    auth_session_days: int = 30
    auth_cookie_secure: bool = True
    # Signs the short-lived cookie that carries the OAuth state between the redirect to the
    # provider and its callback, and keys the hashes of IP addresses behind rate limits. Social
    # sign-in stays off until it is set.
    auth_secret: SecretStr | None = None

    # OAuth providers. Each one is offered only when its client id and secret are both set.
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None

    @field_validator("github_scan_queries", mode="before")
    @classmethod
    def _split_queries(cls, value: object) -> object:
        if isinstance(value, str):
            return [q.strip() for q in value.split(",") if q.strip()]
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
