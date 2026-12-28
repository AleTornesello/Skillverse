"""Runs one GitHub scan against a database: wires the GitHub client, repositories and indexer.

Shared by the command-line worker (`app.scan`) and the scheduled scan endpoint
(`app.api.internal`), so both run exactly the same job.
"""

from dataclasses import dataclass

from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings
from app.core.errors import ScanNotConfiguredError
from app.db.client import MongoDocument
from app.integrations.github.client import GitHubClient
from app.models.catalog import ItemKind
from app.models.index_job import IndexJobStatus
from app.repositories.index_jobs import IndexJobRepository
from app.repositories.items import ItemRepository
from app.repositories.scan_queries import ScanQueryRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.indexer import DEFAULT_SEARCH_PAGE_SIZE, IndexerOptions, IndexerService

# Half of the 900 calls a minute GitHub allows, so that a scan started by hand while the scheduled
# one runs, or downloads, still fit.
_MIN_REQUEST_INTERVAL_SECONDS = 60 / 450

NO_QUERY_MESSAGE = "No scan query is enabled. Add or enable one in the admin page"


@dataclass(frozen=True)
class SearchRange:
    """Search results one scan reads. `None` keeps the configured behaviour."""

    # `None` continues where the previous scan stopped.
    start_page: int | None = None
    pages: int | None = None
    page_size: int | None = None
    # Ids of the queries to search. `None`: every enabled one.
    queries: frozenset[str] | None = None


def ensure_scan_configured(settings: Settings) -> str:
    """The GitHub token scans use; raises when there is none."""
    if settings.github_token is None or not settings.github_token.get_secret_value():
        raise ScanNotConfiguredError(
            "GITHUB_TOKEN is required: GitHub code search rejects anonymous calls"
        )
    return settings.github_token.get_secret_value()


async def run_scan(
    db: AsyncDatabase[MongoDocument],
    settings: Settings,
    *,
    force: bool,
    search: SearchRange = SearchRange(),
) -> IndexJobStatus:
    token = ensure_scan_configured(settings)
    queries = await ScanQueryRepository(db).list_all()
    searched = [
        query.query
        for query in queries
        if query.enabled and (search.queries is None or query.id in search.queries)
    ]
    if not searched:
        # Also keeps a scan without any query from deleting the whole catalog, as no item would
        # match.
        raise ScanNotConfiguredError(NO_QUERY_MESSAGE)
    http = GitHubClient.create_http_client(settings.github_api_url, token)
    try:
        indexer = IndexerService(
            github=GitHubClient(
                http,
                max_backoff_seconds=settings.github_max_backoff_seconds,
                reserve=settings.github_rate_limit_reserve,
                min_request_interval=_MIN_REQUEST_INTERVAL_SECONDS,
            ),
            items={kind: ItemRepository(db, kind) for kind in ItemKind},
            repositories=SourceRepositoryRepository(db),
            jobs=IndexJobRepository(db),
            options=IndexerOptions(
                queries=[query.query for query in queries],
                search_max_pages=search.pages or settings.github_search_max_pages,
                max_repositories=settings.github_max_repositories_per_scan,
                max_file_bytes=settings.github_max_file_bytes,
                time_budget_seconds=settings.github_scan_time_budget_seconds,
                search_page_size=search.page_size or DEFAULT_SEARCH_PAGE_SIZE,
                search_start_page=search.start_page,
                search_queries=None if len(searched) == len(queries) else searched,
            ),
        )
        return await indexer.run(force=force)
    finally:
        await http.aclose()
