"""Scanner entry point: runs one GitHub scan and exits. Meant to be triggered by cron.

    uv run python -m app.scan            # index new or changed repositories
    uv run python -m app.scan --force    # re-index every repository found

Exit code is 0 when the scan succeeded or was partial (e.g. stopped by the rate limit; the next
run continues), and 1 when it failed.
"""

import argparse
import asyncio
import logging
import sys

from app.core.config import Settings, get_settings
from app.core.errors import ScanNotConfiguredError
from app.core.logging import configure_logging
from app.db.client import create_client, get_database
from app.db.indexes import ensure_indexes
from app.models.index_job import IndexJobStatus
from app.services.scan import run_scan

logger = logging.getLogger("app.scan")


async def scan(settings: Settings, *, force: bool) -> IndexJobStatus:
    client = create_client(settings)
    try:
        db = get_database(client, settings)
        await ensure_indexes(db)
        return await run_scan(db, settings, force=force)
    except ScanNotConfiguredError as exc:
        raise SystemExit(exc.message) from exc
    finally:
        await client.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan GitHub for skills and agents.")
    parser.add_argument(
        "--force", action="store_true", help="re-index repositories even if unchanged"
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)
    try:
        status = asyncio.run(scan(settings, force=args.force))
    except Exception:
        logger.exception("scan crashed")
        return 1
    return 1 if status is IndexJobStatus.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
