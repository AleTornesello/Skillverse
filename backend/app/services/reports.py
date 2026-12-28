"""Reports: problems visitors found with a skill, agent or workflow."""

from collections.abc import Callable
from datetime import UTC, datetime, timedelta

from app.core.errors import NotFoundError, RateLimitedError
from app.models.catalog import ItemKind, Page
from app.models.reports import ReportCreate, ReportDocument, ReportRead
from app.repositories.items import ItemRepository
from app.repositories.rate_limits import RateLimitRepository
from app.repositories.reports import ReportRepository

# Anyone may send reports, so each visitor (IP address) gets this many in each window.
MAX_REPORTS_PER_WINDOW = 10
WINDOW = timedelta(hours=1)


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ReportService:
    def __init__(
        self,
        reports: ReportRepository,
        items: dict[ItemKind, ItemRepository],
        limits: RateLimitRepository,
        *,
        now: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._reports = reports
        self._items = items
        self._limits = limits
        self._now = now

    async def _check_limit(self, client: str, now: datetime) -> None:
        window = int(now.timestamp() // WINDOW.total_seconds())
        ends_at = datetime.fromtimestamp((window + 1) * WINDOW.total_seconds(), UTC)
        count = await self._limits.hit(f"reports:{window}:{client}", expires_at=ends_at)
        if count > MAX_REPORTS_PER_WINDOW:
            raise RateLimitedError("You have sent many reports. Please try again in an hour.")

    async def submit(self, data: ReportCreate, *, user_id: str | None, client: str) -> ReportRead:
        """Report an item. `client` tells visitors apart for the limit and is not stored with the
        report. A signed-in user has one report per item: a new one replaces the earlier one."""
        now = self._now()
        await self._check_limit(client, now)
        item = await self._items[data.kind].get(data.item_id)
        if item is None:
            raise NotFoundError(f"{data.kind.value.capitalize()} '{data.item_id}' not found")
        return await self._reports.save(
            ReportDocument(
                user_id=user_id,
                kind=data.kind,
                item_id=item.id,
                item_name=item.name,
                repo_full_name=item.repo_full_name,
                reason=data.reason,
                message=data.message or None,
                created_at=now,
                updated_at=now,
            )
        )

    async def list_reports(self, *, page: int, page_size: int) -> Page[ReportRead]:
        reports, total = await self._reports.list_newest(
            skip=(page - 1) * page_size, limit=page_size
        )
        return Page(items=reports, total=total, page=page, page_size=page_size)

    async def mark_read(self, report_id: str, *, read: bool) -> None:
        if not await self._reports.set_read_at(report_id, self._now() if read else None):
            raise NotFoundError(f"Report '{report_id}' not found")
