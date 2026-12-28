from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel

from app.models.scan_queries import ScanQueryRead


class IndexJobStatus(StrEnum):
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    PARTIAL = "partial"
    FAILED = "failed"


class IndexJobStats(BaseModel):
    repositories_found: int = 0
    repositories_indexed: int = 0
    repositories_unchanged: int = 0
    repositories_failed: int = 0
    items_upserted: int = 0
    items_removed: int = 0


class SearchPosition(BaseModel):
    query: str
    # Results already read. Not a page number, as the page size may differ between scans.
    offset: int


class ScanProgress(BaseModel):
    """Where a scan stopped, so the next one continues from there."""

    # Where each query reads its next results. A list, as queries may hold characters that are
    # special in Mongo field names (`.`, `$`).
    positions: list[SearchPosition] = []
    # Repositories found but not indexed yet (the time budget or rate limit ran out).
    pending_repositories: list[str] = []


class QueryTraceStatus(StrEnum):
    PENDING = "pending"
    RUNNING = "running"
    SUCCEEDED = "succeeded"
    # Stopped by GitHub's rate limit; the next scan searches the same results again.
    PARTIAL = "partial"
    FAILED = "failed"
    # Never started: the scan ended, or had enough repositories, before its turn.
    SKIPPED = "skipped"


class QueryTrace(BaseModel):
    """What one search query of a scan did."""

    query: str
    status: QueryTraceStatus = QueryTraceStatus.PENDING
    # First result page read, and how many were read from there.
    first_page: int | None = None
    pages_read: int = 0
    # Results GitHub has for the query in all; it only serves the first 1,000.
    total_results: int | None = None
    # Repositories no earlier query of the scan had found.
    repositories_found: int = 0
    # Why it failed, stopped early or was skipped.
    error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None


class SearchParams(BaseModel):
    """Which search results a scan was asked to read, with the defaults filled in."""

    # The queries searched, when some were left out (disabled, or not picked). `None`: every query.
    queries: list[str] | None
    # Counted in pages of `page_size`. `None`: each query continued where the last scan stopped.
    start_page: int | None
    # Most pages to read per query.
    pages: int
    page_size: int


class IndexJobDocument(BaseModel):
    """Mongo shape of a document in the `index_jobs` collection (without `_id`)."""

    status: IndexJobStatus
    queries: list[str]
    # `None` for scans older than this field.
    search_params: SearchParams | None = None
    stats: IndexJobStats
    progress: ScanProgress = ScanProgress()
    # One per query, in search order. Empty for scans older than the traces.
    query_traces: list[QueryTrace] = []
    error: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class IndexJobDetailRead(BaseModel):
    """A scan as shown to admins, finished or not."""

    id: str
    status: IndexJobStatus
    # `None` for scans stored before their parameters were kept.
    search_params: SearchParams | None
    stats: IndexJobStats
    # Repositories found but left for the next scan.
    repositories_pending: int
    # One per query, in search order. Empty for scans older than the traces.
    query_traces: list[QueryTrace]
    # Why the scan failed or stopped early.
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class IndexJobRunRead(BaseModel):
    """Outcome of a scan started through the API."""

    status: IndexJobStatus


class ScanOptionsRead(BaseModel):
    """What can be chosen when starting a scan, with the defaults and limits."""

    # The enabled queries. A scan picks them by id.
    queries: list[ScanQueryRead]
    default_pages: int
    max_pages: int
    default_page_size: int
    max_page_size: int
    # GitHub returns no more results per query, so `start_page` * `page_size` stays within it.
    max_results: int


class IndexJobRead(BaseModel):
    """A finished scan, as shown to visitors (e.g. "last scan" in the web app)."""

    status: IndexJobStatus
    started_at: datetime
    finished_at: datetime
