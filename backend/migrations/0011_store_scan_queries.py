"""Store the scan queries in `scan_queries`, where admins manage them.

They used to come from the `GITHUB_SCAN_QUERIES` environment variable. A site that still sets it
keeps its own queries: without them, the next scan would delete every item they found. Any other
site gets the default ones. Nothing reads the variable after this.

Idempotent: queries already stored are left untouched. Applied automatically at start-up (see
`app.services.migrations`).
"""

import logging
from datetime import UTC, datetime

from pydantic_settings import BaseSettings, SettingsConfigDict
from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.repositories.scan_queries import ScanQueryRepository

logger = logging.getLogger("migrations.0011")

DEFAULT_QUERIES = [
    "path:.claude/agents",
    "filename:SKILL.md",
    # GitHub Agentic Workflows: Markdown next to the compiled `.lock.yml` workflows.
    "path:.github/workflows extension:md",
]


class _OldSettings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Comma separated.
    github_scan_queries: str = ""


def queries_to_store() -> list[str]:
    configured = _OldSettings().github_scan_queries.split(",")
    return [query.strip() for query in configured if query.strip()] or DEFAULT_QUERIES


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    queries = queries_to_store()
    await ScanQueryRepository(db).add_missing(queries, now=datetime.now(UTC))
    logger.info("scan queries stored", extra={"queries": len(queries)})
