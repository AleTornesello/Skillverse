"""Write side of the catalog: discovers repositories on GitHub and indexes their skills, agents
and agentic workflows.

Runs as a worker job (see `app.scan`), never inside a user request.
"""

import logging
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime

from app.integrations.github.client import (
    GitHubClient,
    GitHubError,
    GitHubRateLimitError,
)
from app.integrations.github.models import GitHubRepository, GitHubTreeEntry
from app.integrations.github.parsers import (
    Candidate,
    content_hash,
    detect_candidate,
    parse_definition,
)
from app.integrations.github.query import QueryMatcher
from app.models.catalog import CatalogItemDocument, ItemKind, RepositoryDocument
from app.models.index_job import (
    IndexJobDocument,
    IndexJobStats,
    IndexJobStatus,
    QueryTrace,
    ScanProgress,
    SearchParams,
    SearchPosition,
)
from app.repositories.index_jobs import IndexJobRepository
from app.repositories.items import FileActivity, ItemRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.grouping import regroup
from app.services.query_traces import QueryTracer

logger = logging.getLogger(__name__)

DEFAULT_SEARCH_PAGE_SIZE = 50
# GitHub never returns more than 1,000 code search results.
SEARCH_MAX_RESULTS = 1000
# A repository that takes more GitHub calls than this and still hits the rate limit is given up. One
# that hits it sooner only came when little of the quota was left, and is tried again.
LARGE_REPOSITORY_REQUESTS = 1000


@dataclass(frozen=True)
class IndexerOptions:
    queries: list[str]
    search_max_pages: int
    max_repositories: int
    max_file_bytes: int
    # Wall-clock seconds after which the scan stops (between repositories, or between the files
    # of a large one) and ends as partial. Lets the scan finish cleanly inside a serverless
    # function's time limit; the next run skips the repositories that did not change. `None`
    # means no limit.
    time_budget_seconds: float | None = None
    search_page_size: int = DEFAULT_SEARCH_PAGE_SIZE
    # Page every query starts at. `None` continues where the previous scan stopped.
    search_start_page: int | None = None
    # The `queries` this scan searches; `None` means all. The others still decide which files are
    # indexed and kept, so leaving one out never removes its items.
    search_queries: list[str] | None = None


class _TimeBudgetExhaustedError(Exception):
    """The time budget ran out in the middle of a repository."""


@dataclass(frozen=True)
class RepositoryResult:
    unchanged: bool
    upserted: int = 0
    removed: int = 0


def _utcnow() -> datetime:
    return datetime.now(UTC)


def _add_up_to(limit: int, names: list[str | None], found: dict[str, None]) -> int | None:
    """Add the names (`None` is skipped) to `found`. Returns the index of the first new one that
    did not fit in `limit`, or `None` if they all did."""
    for index, name in enumerate(names):
        if name is None or name in found:
            continue
        if len(found) >= limit:
            return index
        found[name] = None
    return None


class IndexerService:
    def __init__(
        self,
        github: GitHubClient,
        items: dict[ItemKind, ItemRepository],
        repositories: SourceRepositoryRepository,
        jobs: IndexJobRepository,
        options: IndexerOptions,
        clock: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._github = github
        self._items = items
        self._repositories = repositories
        self._jobs = jobs
        self._options = options
        self._clock = clock
        self._search_queries = (
            options.queries if options.search_queries is None else options.search_queries
        )
        # Only files matching the queries' path qualifiers are indexed, not the whole repository.
        self._matcher = QueryMatcher(options.queries)

    async def run(self, *, force: bool = False) -> IndexJobStatus:
        """Run one scan: finish what the previous one left, then search the next result pages of
        every query and (re)index the repositories found there."""
        started_at = self._clock()
        stats = IndexJobStats()
        tracer = QueryTracer(
            self._search_queries,
            clock=self._clock,
            save=lambda traces: self._jobs.save_query_traces(job_id, traces),
        )
        job_id = await self._jobs.create(
            IndexJobDocument(
                status=IndexJobStatus.RUNNING,
                queries=self._search_queries,
                search_params=self._search_params(),
                stats=stats,
                query_traces=tracer.traces,
                started_at=started_at,
                created_at=started_at,
                updated_at=started_at,
            )
        )
        logger.info(
            "scan started",
            extra={"job_id": job_id, "queries": len(self._search_queries), "force": force},
        )
        progress = await self._jobs.find_last_progress()
        if self._options.search_start_page is not None:
            # Set before anything can stop the scan, so the next one still starts there.
            offset = (self._options.search_start_page - 1) * self._options.search_page_size
            progress.positions = [
                entry for entry in progress.positions if entry.query not in self._search_queries
            ] + [SearchPosition(query=query, offset=offset) for query in self._search_queries]
        status = IndexJobStatus.SUCCEEDED
        error: str | None = None
        try:
            # Repositories whose items were stored without the repository (by scans cut short
            # before it was saved first) come first, so their project pages come back; then those
            # the previous scan found but did not get to.
            progress.pending_repositories = list(
                dict.fromkeys(await self._orphaned_repositories() + progress.pending_repositories)
            )
            done = set(progress.pending_repositories)
            await self._index_pending(progress, stats, force=force, started_at=started_at)

            if self._budget_exhausted(started_at):
                raise _TimeBudgetExhaustedError
            offsets = {entry.query: entry.offset for entry in progress.positions}
            discovered = await self.discover_repositories(offsets, tracer)
            stats.repositories_found = len(discovered)
            logger.info(
                "scan searched github", extra={"job_id": job_id, "repositories": len(discovered)}
            )
            progress.positions = [
                SearchPosition(query=query, offset=offset) for query, offset in offsets.items()
            ]
            progress.pending_repositories = [name for name in discovered if name not in done]
            await self._index_pending(progress, stats, force=force, started_at=started_at)
        except _TimeBudgetExhaustedError:
            status, error = IndexJobStatus.PARTIAL, "time budget exhausted"
            logger.warning(
                "scan stopped by time budget",
                extra={"job_id": job_id, "pending": len(progress.pending_repositories)},
            )
        except GitHubRateLimitError as exc:
            status, error = IndexJobStatus.PARTIAL, str(exc)
            logger.warning(
                "scan stopped by rate limit",
                extra={
                    "job_id": job_id,
                    "reason": error,
                    "pending": len(progress.pending_repositories),
                },
            )
        except GitHubError as exc:
            status, error = IndexJobStatus.FAILED, str(exc)
            logger.error("scan failed", extra={"job_id": job_id, "github_status": exc.status_code})
        await tracer.skip_rest(error)
        stats.items_removed += await self.prune_unmatched()
        if status is IndexJobStatus.SUCCEEDED and stats.repositories_failed:
            status = IndexJobStatus.PARTIAL

        finished_at = self._clock()
        await self._jobs.finish(
            job_id,
            status=status,
            stats=stats,
            progress=progress,
            error=error,
            finished_at=finished_at,
        )
        logger.info(
            "scan finished",
            extra={
                "job_id": job_id,
                "status": status.value,
                "duration_seconds": round((finished_at - started_at).total_seconds()),
                "github_requests": self._github.requests_sent,
                **stats.model_dump(),
            },
        )
        return status

    def _search_params(self) -> SearchParams:
        options = self._options
        return SearchParams(
            queries=None
            if options.search_queries is None
            else [
                index
                for index, query in enumerate(options.queries)
                if query in options.search_queries
            ],
            start_page=options.search_start_page,
            pages=options.search_max_pages,
            page_size=options.search_page_size,
        )

    async def _index_pending(
        self,
        progress: ScanProgress,
        stats: IndexJobStats,
        *,
        force: bool,
        started_at: datetime,
    ) -> None:
        """Index the pending repositories, removing each one once handled, so those left when the
        time budget or the rate limit stops the scan are the ones the next scan starts with."""
        pending = progress.pending_repositories
        while pending:
            if self._budget_exhausted(started_at):
                raise _TimeBudgetExhaustedError
            full_name = pending[0]
            requests_before = self._github.requests_sent
            try:
                result = await self.index_repository(full_name, force=force, started_at=started_at)
            except (_TimeBudgetExhaustedError, GitHubRateLimitError) as exc:
                requests = self._github.requests_sent - requests_before
                if not (
                    stats.repositories_indexed
                    or stats.repositories_unchanged
                    or stats.repositories_failed
                    or (
                        isinstance(exc, GitHubRateLimitError)
                        and requests <= LARGE_REPOSITORY_REQUESTS
                    )
                ):
                    # Too large even for a scan of its own: retrying it first every time would
                    # keep the scans from ever moving on.
                    pending.pop(0)
                    logger.warning(
                        "repository too large for one scan", extra={"github_requests": requests}
                    )
                raise
            except GitHubError as exc:
                stats.repositories_failed += 1
                logger.warning(
                    "repository indexing failed",
                    extra={"github_status": exc.status_code},
                )
            else:
                if result.unchanged:
                    stats.repositories_unchanged += 1
                else:
                    stats.repositories_indexed += 1
                stats.items_upserted += result.upserted
                stats.items_removed += result.removed
            pending.pop(0)

    async def prune_unmatched(self) -> int:
        """Delete items whose path no longer matches the queries (e.g. after they changed),
        then refresh the counts of the repositories involved and drop the empty ones."""
        removed = 0
        touched: set[str] = set()
        for repository in self._items.values():
            stale = [
                (item_id, repo)
                for item_id, repo, path in await repository.list_paths()
                if not self._matcher.matches(path)
            ]
            if stale:
                removed += await repository.delete_many([item_id for item_id, _ in stale])
                touched.update(repo for _, repo in stale)
        for full_name in sorted(touched):
            await regroup(self._items, full_name)
            await self._repositories.update_counts(
                full_name,
                skills=await self._items[ItemKind.SKILL].count_for_repository(full_name),
                agents=await self._items[ItemKind.AGENT].count_for_repository(full_name),
                workflows=await self._items[ItemKind.WORKFLOW].count_for_repository(full_name),
            )
        if touched:
            # Only repositories whose counts were just refreshed: a repository cut short while
            # its items were written may still hold its counts from before.
            await self._repositories.delete_empty(sorted(touched))
            logger.info("pruned items outside the scan queries", extra={"removed": removed})
        return removed

    async def _orphaned_repositories(self) -> list[str]:
        names: dict[str, None] = {}
        for repository in self._items.values():
            names.update(dict.fromkeys(await repository.repository_names()))
        return await self._repositories.missing(sorted(names))

    def _budget_exhausted(self, started_at: datetime) -> bool:
        budget = self._options.time_budget_seconds
        if budget is None:
            return False
        return (self._clock() - started_at).total_seconds() >= budget

    async def discover_repositories(
        self, offsets: dict[str, int] | None = None, tracer: QueryTracer | None = None
    ) -> list[str]:
        """Public repositories matching any of the scan's code search queries, in discovery order.

        Each query is read from its result number in `offsets` (the first, if absent), which is
        updated to where the next scan should continue once every query has been searched. Queries
        this scan does not search keep their place.

        The repository cap is shared between the queries: each one may fill an equal part of
        what is left, so a query with many results (e.g. `filename:SKILL.md`) cannot crowd out
        the ones after it (e.g. agentic workflows). What a query leaves unused goes to the next.
        """
        previous = offsets or {}
        tracer = tracer or QueryTracer(self._search_queries, clock=self._clock)
        found: dict[str, None] = {}
        queries = self._search_queries
        continue_at = {query: previous.get(query, 0) for query in self._options.queries}
        for position, query in enumerate(queries):
            remaining = self._options.max_repositories - len(found)
            if remaining <= 0:
                await tracer.skip_rest("repository limit reached")
                break
            share = max(1, remaining // (len(queries) - position))
            async with tracer.follow(position) as trace:
                continue_at[query] = await self._search_query(
                    trace, found, offset=continue_at[query], limit=len(found) + share
                )
        if offsets is not None:
            offsets.clear()
            offsets.update(continue_at)
        return list(found)

    async def _search_query(
        self, trace: QueryTrace, found: dict[str, None], *, offset: int, limit: int
    ) -> int:
        """Add the public repositories matching the trace's query to `found`, page by page from the
        result number `offset`, until it holds `limit` repositories or the scan's pages are read.
        Returns the offset to continue at: 0 again after the last result."""
        page_size = self._options.search_page_size
        last_page = SEARCH_MAX_RESULTS // page_size
        first_page = offset // page_size + 1
        if first_page > last_page:
            offset, first_page = 0, 1
        trace.first_page = first_page
        for page in range(first_page, first_page + self._options.search_max_pages):
            result = await self._github.search_code(trace.query, page=page, per_page=page_size)
            trace.pages_read += 1
            trace.total_results = result.total_count
            page_start = (page - 1) * page_size
            # The first page may start with results the previous scan already read.
            skipped = max(0, offset - page_start)
            names = [
                None if item.repository.private else item.repository.full_name
                for item in result.items
            ]
            known = len(found)
            added = _add_up_to(limit, names[skipped:], found)
            trace.repositories_found += len(found) - known
            if added is not None:
                return page_start + skipped + added
            if not names or page >= last_page or page * page_size >= result.total_count:
                return 0
        return (first_page - 1 + self._options.search_max_pages) * page_size

    async def index_repository(
        self, full_name: str, *, force: bool = False, started_at: datetime | None = None
    ) -> RepositoryResult:
        """Index one repository; with `started_at`, stop between files once the scan's time
        budget is spent, as a large repository can outlast the host's time limit."""
        repo = await self._github.get_repository(full_name)
        if repo.private:
            return RepositoryResult(unchanged=True)
        # Use the canonical name GitHub returns (search results may differ in case).
        full_name = repo.full_name
        branch = await self._github.get_branch(full_name, repo.default_branch)
        commit_sha = branch.commit.sha
        state = await self._repositories.get_index_state(full_name)
        if not force and state == (commit_sha, self._options.queries):
            await self.backfill_activity(full_name, commit_sha)
            return RepositoryResult(unchanged=True)

        tree = await self._github.get_tree(full_name, commit_sha)
        if tree.truncated:
            logger.warning("repository tree truncated", extra={"entries": len(tree.tree)})

        now = self._clock()
        # Save the repository before its items, so the project page of every stored item exists
        # even when the scan is cut short (rate limit, failed request, killed function) while
        # the items are written. It keeps the commit it was last fully indexed at (none for a
        # new repository) until the end, so an interrupted repository is indexed again next run.
        previous_sha, previous_queries = state or ("", [])
        await self._save_repository(repo, previous_sha, previous_queries, now)

        known: dict[str, FileActivity] = {}
        for repository in self._items.values():
            known |= await repository.file_activity(full_name)

        upserted = 0
        for entry in tree.tree:
            candidate = self._select(entry)
            if candidate is None:
                continue
            if started_at is not None and self._budget_exhausted(started_at):
                raise _TimeBudgetExhaustedError
            text = await self._github.get_file_text(full_name, entry.path, commit_sha)
            fields = parse_definition(entry.path, text[: self._options.max_file_bytes], candidate)
            if fields is None:
                continue
            last_commit_at = await self._last_commit_at(
                full_name, entry, commit_sha, known.get(entry.path)
            )
            await self._items[candidate.kind].upsert(
                CatalogItemDocument(
                    **fields.model_dump(),
                    content_hash=content_hash(fields.name, fields.body),
                    repo_full_name=full_name,
                    path=entry.path,
                    commit_sha=commit_sha,
                    blob_sha=entry.sha,
                    last_commit_at=last_commit_at,
                    repo_stars=repo.stargazers_count,
                    html_url=f"{repo.html_url}/blob/{commit_sha}/{entry.path}",
                    indexed_at=now,
                    created_at=now,
                    updated_at=now,
                )
            )
            upserted += 1

        removed = 0
        for repository in self._items.values():
            removed += await repository.delete_stale(full_name, commit_sha)
        await regroup(self._items, full_name)
        await self._save_repository(repo, commit_sha, self._options.queries, now)
        return RepositoryResult(unchanged=False, upserted=upserted, removed=removed)

    async def _save_repository(
        self, repo: GitHubRepository, commit_sha: str, queries: list[str], now: datetime
    ) -> None:
        counts = {
            kind: await repository.count_for_repository(repo.full_name)
            for kind, repository in self._items.items()
        }
        document = self._repository_document(repo, commit_sha, counts, now)
        document.scan_queries = list(queries)
        await self._repositories.upsert(document)

    async def _last_commit_at(
        self,
        full_name: str,
        entry: GitHubTreeEntry,
        commit_sha: str,
        known: FileActivity | None,
    ) -> datetime | None:
        """The file's last commit date. Reused from the previous scan when the file's content
        (its blob id) is the same, so only new or changed files cost a GitHub call."""
        if (
            known is not None
            and known.last_commit_at is not None
            and entry.sha is not None
            and known.blob_sha == entry.sha
        ):
            return known.last_commit_at
        return await self._github.get_last_commit_date(full_name, entry.path, commit_sha)

    async def backfill_activity(self, full_name: str, commit_sha: str) -> int:
        """Fetch the last commit date of the repository's items that have none (indexed before
        it was stored), without re-indexing an unchanged repository. Returns how many were set."""
        filled = 0
        for repository in self._items.values():
            for missing in await repository.list_missing_activity(full_name):
                date = await self._github.get_last_commit_date(full_name, missing.path, commit_sha)
                if date is not None:
                    await repository.set_last_commit_at(missing.item_id, date)
                    filled += 1
        if filled:
            await regroup(self._items, full_name)
            logger.info("backfilled last activity", extra={"items": filled})
        return filled

    def _select(self, entry: GitHubTreeEntry) -> Candidate | None:
        """The definition a tree entry may hold, if it is a file worth fetching."""
        if entry.type != "blob" or not self._matcher.matches(entry.path):
            return None
        candidate = detect_candidate(entry.path)
        if candidate is None:
            return None
        if entry.size is not None and entry.size > self._options.max_file_bytes:
            logger.info(
                "skipping oversized file",
                extra={"kind": candidate.kind.value, "size": entry.size},
            )
            return None
        return candidate

    @staticmethod
    def _repository_document(
        repo: GitHubRepository, commit_sha: str, counts: dict[ItemKind, int], now: datetime
    ) -> RepositoryDocument:
        return RepositoryDocument(
            full_name=repo.full_name,
            owner=repo.owner.login,
            name=repo.name,
            description=repo.description,
            html_url=repo.html_url,
            default_branch=repo.default_branch,
            stars=repo.stargazers_count,
            language=repo.language,
            topics=repo.topics,
            commit_sha=commit_sha,
            skills_count=counts[ItemKind.SKILL],
            agents_count=counts[ItemKind.AGENT],
            workflows_count=counts[ItemKind.WORKFLOW],
            indexed_at=now,
            created_at=now,
            updated_at=now,
        )
