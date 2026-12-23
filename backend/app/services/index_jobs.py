"""Scanner runs as seen by the web-facing API. `app.services.scan` runs them."""

from datetime import UTC, datetime, timedelta

from app.core.errors import NotFoundError, ScanRunningError
from app.models.catalog import Page
from app.models.index_job import IndexJobDetailRead, IndexJobRead, IndexJobStatus
from app.repositories.index_jobs import IndexJobRepository

# A partial run (time budget or rate limit hit) still saved what it indexed and the next run
# resumes from there, so it counts as a scan. Failed and still-running jobs do not.
_COMPLETED_STATUSES = [IndexJobStatus.SUCCEEDED, IndexJobStatus.PARTIAL]

# Longest a scan runs on Vercel. One the host killed stays "running" for good, so older ones do not
# count as running.
_MAX_SCAN_DURATION = timedelta(minutes=5)


class IndexJobService:
    def __init__(self, jobs: IndexJobRepository) -> None:
        self._jobs = jobs

    async def list_jobs(self, *, page: int, page_size: int) -> Page[IndexJobDetailRead]:
        jobs, total = await self._jobs.list_newest(skip=(page - 1) * page_size, limit=page_size)
        return Page(items=jobs, total=total, page=page, page_size=page_size)

    async def ensure_no_scan_running(self) -> None:
        """Two scans at once would search the same results and overwrite each other's progress."""
        if await self._jobs.has_running_since(datetime.now(UTC) - _MAX_SCAN_DURATION):
            raise ScanRunningError("A scan is already running. Wait until it finishes")

    async def get_last_scan(self) -> IndexJobRead:
        job = await self._jobs.find_last_finished(_COMPLETED_STATUSES)
        if job is None:
            raise NotFoundError("No scan has finished yet")
        return job
