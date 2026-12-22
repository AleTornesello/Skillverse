from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel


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


class IndexJobDocument(BaseModel):
    """Mongo shape of a document in the `index_jobs` collection (without `_id`)."""

    status: IndexJobStatus
    queries: list[str]
    stats: IndexJobStats
    progress: ScanProgress = ScanProgress()
    error: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class IndexJobDetailRead(BaseModel):
    """A scan as shown to admins, finished or not."""

    id: str
    status: IndexJobStatus
    stats: IndexJobStats
    # Repositories found but left for the next scan.
    repositories_pending: int
    # Why the scan failed or stopped early.
    error: str | None
    started_at: datetime
    finished_at: datetime | None


class IndexJobRunRead(BaseModel):
    """Outcome of a scan started through the API."""

    status: IndexJobStatus


class IndexJobRead(BaseModel):
    """A finished scan, as shown to visitors (e.g. "last scan" in the web app)."""

    status: IndexJobStatus
    started_at: datetime
    finished_at: datetime
