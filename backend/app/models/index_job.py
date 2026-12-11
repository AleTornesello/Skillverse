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


class IndexJobDocument(BaseModel):
    """Mongo shape of a document in the `index_jobs` collection (without `_id`)."""

    status: IndexJobStatus
    queries: list[str]
    stats: IndexJobStats
    error: str | None = None
    started_at: datetime
    finished_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class IndexJobRunRead(BaseModel):
    """Outcome of a scan started through the API."""

    status: IndexJobStatus


class IndexJobRead(BaseModel):
    """A finished scan, as shown to visitors (e.g. "last scan" in the web app)."""

    status: IndexJobStatus
    started_at: datetime
    finished_at: datetime
