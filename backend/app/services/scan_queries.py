"""Scan queries as managed by admins. `app.services.scan` searches GitHub with them."""

from collections.abc import Callable
from datetime import UTC, datetime

from app.core.errors import NotFoundError
from app.models.catalog import Page
from app.models.scan_queries import (
    ScanQueryCreate,
    ScanQueryDocument,
    ScanQueryRead,
    ScanQueryUpdate,
)
from app.repositories.scan_queries import ScanQueryRepository


def _utcnow() -> datetime:
    return datetime.now(UTC)


class ScanQueryService:
    def __init__(
        self, queries: ScanQueryRepository, *, now: Callable[[], datetime] = _utcnow
    ) -> None:
        self._queries = queries
        self._now = now

    async def list_queries(self, *, page: int, page_size: int) -> Page[ScanQueryRead]:
        queries, total = await self._queries.list_page(skip=(page - 1) * page_size, limit=page_size)
        return Page(items=queries, total=total, page=page, page_size=page_size)

    async def list_enabled(self) -> list[ScanQueryRead]:
        return [query for query in await self._queries.list_all() if query.enabled]

    async def create(self, data: ScanQueryCreate) -> ScanQueryRead:
        now = self._now()
        return await self._queries.create(
            ScanQueryDocument(
                query=data.query, enabled=data.enabled, created_at=now, updated_at=now
            )
        )

    async def update(self, query_id: str, data: ScanQueryUpdate) -> ScanQueryRead:
        fields = {**data.model_dump(exclude_none=True), "updated_at": self._now()}
        query = await self._queries.update(query_id, fields)
        if query is None:
            raise NotFoundError(f"Scan query '{query_id}' not found")
        return query

    async def delete(self, query_id: str) -> None:
        if not await self._queries.delete(query_id):
            raise NotFoundError(f"Scan query '{query_id}' not found")
