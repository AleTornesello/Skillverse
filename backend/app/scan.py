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
from app.core.logging import configure_logging
from app.db.client import create_client, get_database
from app.db.indexes import ensure_indexes
from app.integrations.github.client import GitHubClient
from app.models.catalog import ItemKind
from app.models.index_job import IndexJobStatus
from app.repositories.index_jobs import IndexJobRepository
from app.repositories.items import ItemRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.indexer import IndexerOptions, IndexerService

logger = logging.getLogger("app.scan")


async def run_scan(settings: Settings, *, force: bool) -> IndexJobStatus:
    if settings.github_token is None or not settings.github_token.get_secret_value():
        raise SystemExit("GITHUB_TOKEN is required: GitHub code search rejects anonymous calls")

    client = create_client(settings)
    http = GitHubClient.create_http_client(
        settings.github_api_url, settings.github_token.get_secret_value()
    )
    try:
        db = get_database(client, settings)
        await ensure_indexes(db)
        indexer = IndexerService(
            github=GitHubClient(http, max_backoff_seconds=settings.github_max_backoff_seconds),
            items={kind: ItemRepository(db, kind) for kind in ItemKind},
            repositories=SourceRepositoryRepository(db),
            jobs=IndexJobRepository(db),
            options=IndexerOptions(
                queries=settings.github_scan_queries,
                search_max_pages=settings.github_search_max_pages,
                max_repositories=settings.github_max_repositories_per_scan,
                max_file_bytes=settings.github_max_file_bytes,
            ),
        )
        return await indexer.run(force=force)
    finally:
        await http.aclose()
        await client.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan GitHub for skills and agents.")
    parser.add_argument(
        "--force", action="store_true", help="re-index repositories even if unchanged"
    )
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)
    status = asyncio.run(run_scan(settings, force=args.force))
    return 1 if status is IndexJobStatus.FAILED else 0


if __name__ == "__main__":
    sys.exit(main())
