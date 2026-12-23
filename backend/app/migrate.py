"""Applies pending database migrations and exits. The API also does this when it starts.

    uv run python -m app.migrate

Exit code is 0 when every migration is applied (or another process is applying them), and 1
when one failed.
"""

import asyncio
import logging
import sys

from pymongo.errors import PyMongoError

from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.client import create_client, get_database
from app.db.indexes import ensure_indexes
from app.services.migrations import MigrationError, MigrationReport, apply_pending_migrations

logger = logging.getLogger("app.migrate")


async def migrate(settings: Settings) -> MigrationReport:
    client = create_client(settings)
    try:
        db = get_database(client, settings)
        await ensure_indexes(db)
        return await apply_pending_migrations(db)
    finally:
        await client.close()


def main() -> int:
    settings = get_settings()
    configure_logging(settings.log_level)
    try:
        report = asyncio.run(migrate(settings))
    except (MigrationError, PyMongoError):
        logger.exception("migration failed")
        return 1
    if report.locked_out:
        logger.info("another process is applying migrations", extra={"pending": report.pending})
    else:
        logger.info("migrations up to date", extra={"applied": report.applied})
    return 0


if __name__ == "__main__":
    sys.exit(main())
