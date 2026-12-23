"""Follows each search query of a scan, so admins can see which ran and how each one ended."""

from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from datetime import datetime

from app.integrations.github.client import GitHubError, GitHubRateLimitError
from app.models.index_job import QueryTrace, QueryTraceStatus


class QueryTracer:
    """One trace per query. They are saved whenever a query starts or ends, so a scan that is
    still running, or was killed, shows how far it got."""

    def __init__(
        self,
        queries: list[str],
        *,
        clock: Callable[[], datetime],
        save: Callable[[list[QueryTrace]], Awaitable[None]] | None = None,
    ) -> None:
        self.traces = [QueryTrace(query=query) for query in queries]
        self._clock = clock
        self._save_traces = save

    async def _save(self) -> None:
        if self._save_traces is not None:
            await self._save_traces(self.traces)

    @asynccontextmanager
    async def follow(self, position: int) -> AsyncIterator[QueryTrace]:
        """Run the query at `position` inside this block; GitHub errors are noted and re-raised."""
        trace = self.traces[position]
        trace.status = QueryTraceStatus.RUNNING
        trace.started_at = self._clock()
        await self._save()
        try:
            yield trace
        except GitHubError as exc:
            limited = isinstance(exc, GitHubRateLimitError)
            trace.status = QueryTraceStatus.PARTIAL if limited else QueryTraceStatus.FAILED
            trace.error = str(exc)
            raise
        else:
            trace.status = QueryTraceStatus.SUCCEEDED
        finally:
            trace.finished_at = self._clock()
            await self._save()

    async def skip_rest(self, reason: str | None) -> None:
        """Mark the queries that never started as skipped, because of `reason`."""
        pending = [t for t in self.traces if t.status is QueryTraceStatus.PENDING]
        for trace in pending:
            trace.status = QueryTraceStatus.SKIPPED
            trace.error = reason
        if pending:
            await self._save()
