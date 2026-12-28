"""In-memory stand-ins for the Mongo repositories, for tests that need no database.

They mirror the public methods of the real repositories in `app.repositories`; the real ones
are covered against MongoDB in `test_repositories_mongo.py`.
"""

import re
from collections import Counter
from datetime import UTC, datetime
from typing import Any

from app.core.errors import ConflictError, ScanQueryExistsError, UsernameTakenError
from app.core.permissions import Role
from app.models.auth import SessionDocument, UserDocument
from app.models.catalog import (
    CatalogItemDocument,
    CatalogItemRead,
    CatalogItemSummary,
    ItemGrouping,
    ItemKind,
    ItemVariant,
    ModelFamily,
    RepositoryDocument,
    RepositoryRead,
    Tool,
)
from app.models.favorites import FavoriteDocument
from app.models.index_job import (
    IndexJobDetailRead,
    IndexJobDocument,
    IndexJobRead,
    IndexJobStats,
    IndexJobStatus,
    QueryTrace,
    ScanProgress,
)
from app.models.reports import ReportDocument, ReportRead
from app.models.scan_queries import ScanQueryDocument, ScanQueryRead
from app.models.stats import RepositoryStats
from app.repositories.items import (
    CategoryCount,
    CollectionStats,
    FileActivity,
    ItemFilter,
    ItemSort,
    MissingActivity,
    StoredVariant,
)
from app.repositories.source_repositories import RepositoriesSummary
from app.repositories.users import StoredUser
from app.services.stats import week_start

_NO_DATE = datetime.min.replace(tzinfo=UTC)


def _in_repository(repository: str, repo_full_name: str) -> bool:
    if "/" in repository:
        return repo_full_name.lower() == repository.lower()
    return repo_full_name.lower().startswith(f"{repository.lower()}/")


def _matches(f: ItemFilter, doc: CatalogItemDocument, item_id: str) -> bool:
    activity = doc.last_activity_at
    return (
        doc.is_primary
        and (f.item_ids is None or item_id in f.item_ids)
        and (f.category is None or doc.category == f.category)
        and (f.subcategory is None or doc.subcategory == f.subcategory)
        and (f.model_family is None or f.model_family in doc.model_families)
        and (f.repo_full_name is None or doc.repo_full_name == f.repo_full_name)
        and (not f.repository or _in_repository(f.repository, doc.repo_full_name))
        and (f.updated_after is None or (activity is not None and activity >= f.updated_after))
        and (not f.min_stars or doc.repo_stars >= f.min_stars)
        and (f.updated_before is None or (activity is not None and activity < f.updated_before))
        and (not f.q or f.q.lower() in f"{doc.name} {doc.description}".lower())
    )


class FakeItemRepository:
    def __init__(self, kind: ItemKind) -> None:
        self.kind = kind
        self.documents: dict[str, CatalogItemDocument] = {}  # id -> document
        self._next_id = 0

    def _id_for(self, repo_full_name: str, path: str) -> str | None:
        for item_id, doc in self.documents.items():
            if doc.repo_full_name == repo_full_name and doc.path == path:
                return item_id
        return None

    def _read(self, item_id: str) -> CatalogItemRead:
        data: dict[str, Any] = self.documents[item_id].model_dump()
        return CatalogItemRead.model_validate({**data, "id": item_id, "kind": self.kind})

    async def find(
        self,
        item_filter: ItemFilter,
        *,
        sort: ItemSort,
        skip: int,
        limit: int,
        per_repo: int | None = None,
    ) -> tuple[list[CatalogItemSummary], int]:
        ids = [
            item_id
            for item_id, doc in self.documents.items()
            if _matches(item_filter, doc, item_id)
        ]
        if sort is ItemSort.CATEGORY:
            ids.sort(key=lambda i: (self.documents[i].category, self.documents[i].name))
        elif sort is ItemSort.RECENT:
            ids.sort(key=lambda i: self.documents[i].indexed_at, reverse=True)
        elif sort is ItemSort.UPDATED:
            # Unknown dates last, like MongoDB sorts nulls in a descending sort.
            ids.sort(key=lambda i: self.documents[i].last_activity_at or _NO_DATE, reverse=True)
        elif sort in (ItemSort.STARS_DESC, ItemSort.STARS_ASC):
            # Newest first on equal stars (unknown dates last), then the stars, both stable.
            ids.sort(key=lambda i: self.documents[i].last_activity_at or _NO_DATE, reverse=True)
            ids.sort(
                key=lambda i: self.documents[i].repo_stars, reverse=sort is ItemSort.STARS_DESC
            )
        else:
            ids.sort(key=lambda i: self.documents[i].name)
        if per_repo is not None:
            seen: dict[str, int] = {}
            rounds: dict[str, int] = {}
            for i in ids:
                repo = self.documents[i].repo_full_name
                rounds[i] = seen.get(repo, 0) // per_repo
                seen[repo] = seen.get(repo, 0) + 1
            ids.sort(key=lambda i: rounds[i])  # stable: keeps the sort order within a round
        page = [CatalogItemSummary.model_validate(self._read(i).model_dump()) for i in ids]
        return page[skip : skip + limit], len(ids)

    async def get(self, item_id: str) -> CatalogItemRead | None:
        return self._read(item_id) if item_id in self.documents else None

    async def get_many(self, item_ids: list[str]) -> dict[str, CatalogItemSummary]:
        return {
            i: CatalogItemSummary.model_validate(self._read(i).model_dump())
            for i in item_ids
            if i in self.documents
        }

    async def category_counts(
        self, item_filter: ItemFilter, *, skip: int, limit: int
    ) -> tuple[list[CategoryCount], int]:
        counts: dict[str, Counter[str | None]] = {}
        for item_id, doc in self.documents.items():
            if _matches(item_filter, doc, item_id):
                counts.setdefault(doc.category, Counter())[doc.subcategory] += 1
        rows = [
            CategoryCount(
                slug=slug,
                count=subcategories.total(),
                subcategories={sub: n for sub, n in subcategories.items() if sub is not None},
            )
            for slug, subcategories in sorted(counts.items())
        ]
        return rows[skip : skip + limit], len(rows)

    async def stats(self, updated_since: list[datetime]) -> CollectionStats:
        docs = [doc for doc in self.documents.values() if doc.is_primary]

        def count(keys: list[Any]) -> dict[Any, int]:
            counts: dict[Any, int] = {}
            for key in keys:
                counts[key] = counts.get(key, 0) + 1
            return counts

        return CollectionStats(
            total=len(docs),
            categories=count([doc.category for doc in docs]),
            model_families=count([f.value for doc in docs for f in doc.model_families]),
            tools=count(
                [t.value for doc in docs for t in {doc.tool, *(v.tool for v in doc.variants)}]
            ),
            engines=count(
                [doc.workflow.engine if doc.workflow else None for doc in docs]
                if self.kind is ItemKind.WORKFLOW
                else []
            ),
            updated_since=[
                sum(
                    1
                    for doc in docs
                    if doc.last_activity_at is not None and doc.last_activity_at >= since
                )
                for since in updated_since
            ],
            added_by_week=count([week_start(doc.created_at) for doc in docs]),
        )

    async def upsert(self, document: CatalogItemDocument) -> None:
        item_id = self._id_for(document.repo_full_name, document.path)
        if item_id is None:
            self._next_id += 1
            item_id = f"{self._next_id:024x}"
        else:
            document = document.model_copy(
                update={"created_at": self.documents[item_id].created_at}
            )
        self.documents[item_id] = document

    async def delete_stale(self, repo_full_name: str, commit_sha: str) -> int:
        stale = [
            item_id
            for item_id, doc in self.documents.items()
            if doc.repo_full_name == repo_full_name and doc.commit_sha != commit_sha
        ]
        for item_id in stale:
            del self.documents[item_id]
        return len(stale)

    async def set_tool_by_path(self, path_pattern: str, tool: Tool, family: ModelFamily) -> int:
        matched = [i for i, d in self.documents.items() if re.search(path_pattern, d.path)]
        for item_id in matched:
            self.documents[item_id] = self.documents[item_id].model_copy(
                update={"tool": tool, "model_family": family}
            )
        return len(matched)

    async def set_model_family(self, item_ids: list[str], family: ModelFamily) -> int:
        changed = [i for i in item_ids if i in self.documents]
        for item_id in changed:
            self.documents[item_id] = self.documents[item_id].model_copy(
                update={"model_family": family}
            )
        return len(changed)

    async def list_names(self) -> list[tuple[str, str, str, str | None]]:
        return [(i, d.name, d.category, d.subcategory) for i, d in self.documents.items()]

    async def set_repo_stars(self, repo_full_name: str, stars: int) -> int:
        changed = 0
        for item_id, doc in self.documents.items():
            if doc.repo_full_name == repo_full_name and doc.repo_stars != stars:
                self.documents[item_id] = doc.model_copy(update={"repo_stars": stars})
                changed += 1
        return changed

    async def set_category(
        self, item_ids: list[str], category: str, subcategory: str | None
    ) -> int:
        changed = [i for i in item_ids if i in self.documents]
        for item_id in changed:
            self.documents[item_id] = self.documents[item_id].model_copy(
                update={"category": category, "subcategory": subcategory}
            )
        return len(changed)

    async def file_activity(self, repo_full_name: str) -> dict[str, FileActivity]:
        return {
            d.path: FileActivity(blob_sha=d.blob_sha, last_commit_at=d.last_commit_at)
            for d in self.documents.values()
            if d.repo_full_name == repo_full_name
        }

    async def list_missing_activity(self, repo_full_name: str) -> list[MissingActivity]:
        return [
            MissingActivity(item_id=i, path=d.path)
            for i, d in self.documents.items()
            if d.repo_full_name == repo_full_name and d.last_commit_at is None
        ]

    async def set_last_commit_at(self, item_id: str, last_commit_at: datetime) -> None:
        if item_id in self.documents:
            self.documents[item_id] = self.documents[item_id].model_copy(
                update={"last_commit_at": last_commit_at}
            )

    async def list_paths(self) -> list[tuple[str, str, str]]:
        return [(i, d.repo_full_name, d.path) for i, d in self.documents.items()]

    async def delete_many(self, item_ids: list[str]) -> int:
        removed = [i for i in item_ids if self.documents.pop(i, None) is not None]
        return len(removed)

    async def repository_names(self) -> list[str]:
        return list(dict.fromkeys(d.repo_full_name for d in self.documents.values()))

    async def count_for_repository(self, repo_full_name: str) -> int:
        return sum(
            1
            for d in self.documents.values()
            if d.repo_full_name == repo_full_name and d.is_primary
        )

    async def list_variants(self, repo_full_name: str | None = None) -> list[StoredVariant]:
        return [
            StoredVariant(
                item_id=item_id,
                repo_full_name=doc.repo_full_name,
                content_hash=doc.content_hash,
                variant=ItemVariant.model_validate(doc.model_dump()),
            )
            for item_id, doc in self.documents.items()
            if repo_full_name is None or doc.repo_full_name == repo_full_name
        ]

    async def apply_grouping(self, grouping: dict[str, ItemGrouping]) -> None:
        for item_id, group in grouping.items():
            self.documents[item_id] = self.documents[item_id].model_copy(
                update={
                    "is_primary": group.is_primary,
                    "variants": group.variants,
                    "model_families": group.model_families,
                    "last_activity_at": group.last_activity_at,
                }
            )


def _count_weeks(moments: list[datetime]) -> dict[datetime, int]:
    counts: dict[datetime, int] = {}
    for moment in moments:
        week = week_start(moment)
        counts[week] = counts.get(week, 0) + 1
    return counts


def _repository_stats(doc: RepositoryDocument) -> RepositoryStats:
    return RepositoryStats.model_validate(doc.model_dump())


class FakeSourceRepositoryRepository:
    def __init__(self) -> None:
        self.documents: dict[str, RepositoryDocument] = {}

    async def get(self, full_name: str) -> RepositoryRead | None:
        doc = self.documents.get(full_name)
        return None if doc is None else RepositoryRead.model_validate(doc.model_dump())

    async def missing(self, full_names: list[str]) -> list[str]:
        return [name for name in full_names if name not in self.documents]

    async def list_stars(self) -> list[tuple[str, int]]:
        return [(name, doc.stars) for name, doc in self.documents.items()]

    async def most_starred(self, limit: int) -> list[RepositoryStats]:
        docs = sorted(self.documents.values(), key=lambda d: (-d.stars, d.full_name))
        return [_repository_stats(doc) for doc in docs[:limit]]

    async def summary(self, *, limit: int) -> RepositoriesSummary:
        docs = list(self.documents.values())
        languages: dict[str, int] = {}
        for doc in docs:
            if doc.language is not None:
                languages[doc.language] = languages.get(doc.language, 0) + 1

        def size(doc: RepositoryDocument) -> int:
            return doc.skills_count + doc.agents_count + doc.workflows_count

        largest = sorted(docs, key=lambda d: (-size(d), -d.stars, d.full_name))
        return RepositoriesSummary(
            total=len(docs),
            owners=len({doc.owner for doc in docs}),
            stars=sum(doc.stars for doc in docs),
            languages=sorted(languages.items(), key=lambda p: (-p[1], p[0]))[:limit],
            largest=[_repository_stats(doc) for doc in largest[:limit]],
            added_by_week=_count_weeks([doc.created_at for doc in docs]),
        )

    async def get_index_state(self, full_name: str) -> tuple[str, list[str]] | None:
        doc = self.documents.get(full_name)
        return None if doc is None else (doc.commit_sha, list(doc.scan_queries))

    async def update_counts(
        self, full_name: str, *, skills: int, agents: int, workflows: int
    ) -> None:
        if full_name in self.documents:
            self.documents[full_name] = self.documents[full_name].model_copy(
                update={
                    "skills_count": skills,
                    "agents_count": agents,
                    "workflows_count": workflows,
                }
            )

    async def delete_empty(self, full_names: list[str]) -> int:
        empty = [
            name
            for name, doc in self.documents.items()
            if name in full_names
            and doc.skills_count == 0
            and doc.agents_count == 0
            and doc.workflows_count == 0
        ]
        for name in empty:
            del self.documents[name]
        return len(empty)

    async def upsert(self, document: RepositoryDocument) -> None:
        self.documents[document.full_name] = document


class FakeIndexJobRepository:
    def __init__(self) -> None:
        self.jobs: dict[str, IndexJobDocument] = {}

    async def create(self, document: IndexJobDocument) -> str:
        job_id = str(len(self.jobs) + 1)
        self.jobs[job_id] = document
        return job_id

    async def save_query_traces(self, job_id: str, traces: list[QueryTrace]) -> None:
        # Copied, as Mongo would: later changes only count once saved.
        copies = [trace.model_copy() for trace in traces]
        self.jobs[job_id] = self.jobs[job_id].model_copy(update={"query_traces": copies})

    async def finish(
        self,
        job_id: str,
        *,
        status: IndexJobStatus,
        stats: IndexJobStats,
        progress: ScanProgress,
        error: str | None,
        finished_at: datetime,
    ) -> None:
        self.jobs[job_id] = self.jobs[job_id].model_copy(
            update={
                "status": status,
                "stats": stats,
                "progress": progress,
                "error": error,
                "finished_at": finished_at,
            }
        )

    async def has_running_since(self, since: datetime) -> bool:
        return any(
            job.status is IndexJobStatus.RUNNING and job.started_at > since
            for job in self.jobs.values()
        )

    async def find_last_finished(self, statuses: list[IndexJobStatus]) -> IndexJobRead | None:
        finished = [job for job in self.jobs.values() if job.status in statuses and job.finished_at]
        if not finished:
            return None
        last = max(finished, key=lambda job: job.finished_at or _NO_DATE)
        return IndexJobRead.model_validate(last.model_dump())

    async def list_newest(self, *, skip: int, limit: int) -> tuple[list[IndexJobDetailRead], int]:
        newest = sorted(self.jobs.items(), key=lambda row: row[1].started_at, reverse=True)
        jobs = [
            IndexJobDetailRead(
                id=job_id,
                repositories_pending=len(job.progress.pending_repositories),
                **job.model_dump(
                    include={
                        "status",
                        "search_params",
                        "stats",
                        "query_traces",
                        "error",
                        "started_at",
                        "finished_at",
                    }
                ),
            )
            for job_id, job in newest
        ]
        return jobs[skip : skip + limit], len(jobs)

    async def find_last_progress(self) -> ScanProgress:
        # The fake clock may stand still between scans, so the last one created wins.
        finished = [job for job in self.jobs.values() if job.finished_at]
        return finished[-1].progress.model_copy(deep=True) if finished else ScanProgress()


class FakeUserRepository:
    """Mirrors `UserRepository`, including its unique keys (username, provider identity)."""

    def __init__(self) -> None:
        self.users: dict[str, StoredUser] = {}

    async def create(self, document: UserDocument) -> StoredUser:
        for user in self.users.values():
            if user.username_key == document.username_key:
                raise UsernameTakenError("This username is already taken")
            taken = {(i.provider, i.subject) for i in user.identities}
            if any((i.provider, i.subject) in taken for i in document.identities):
                raise ConflictError("This account is already linked to another user")
        user_id = f"{len(self.users) + 1:024x}"
        stored = StoredUser.model_validate({**document.model_dump(), "id": user_id})
        self.users[user_id] = stored
        return stored

    async def get(self, user_id: str) -> StoredUser | None:
        return self.users.get(user_id)

    async def find_by_username(self, username: str) -> StoredUser | None:
        return next((u for u in self.users.values() if u.username_key == username.lower()), None)

    async def find_by_identity(self, provider: str, subject: str) -> StoredUser | None:
        for user in self.users.values():
            if any(i.provider == provider and i.subject == subject for i in user.identities):
                return user
        return None

    async def record_login(
        self,
        user_id: str,
        *,
        at: datetime,
        display_name: str | None = None,
        avatar_url: str | None = None,
    ) -> StoredUser | None:
        user = self.users.get(user_id)
        if user is None:
            return None
        update: dict[str, Any] = {"last_login_at": at, "updated_at": at}
        if display_name is not None:
            update["display_name"] = display_name
        if avatar_url is not None:
            update["avatar_url"] = avatar_url
        self.users[user_id] = user.model_copy(update=update)
        return self.users[user_id]

    async def set_role(self, username: str, role: Role, *, at: datetime) -> StoredUser | None:
        user = await self.find_by_username(username)
        if user is None:
            return None
        self.users[user.id] = user.model_copy(update={"role": role, "updated_at": at})
        return self.users[user.id]

    async def delete(self, user_id: str) -> None:
        self.users.pop(user_id, None)


class FakeSessionRepository:
    def __init__(self) -> None:
        self.sessions: dict[str, SessionDocument] = {}  # token hash -> session

    async def create(self, document: SessionDocument) -> None:
        self.sessions[document.token_hash] = document

    async def find_active(self, token_hash: str, *, now: datetime) -> SessionDocument | None:
        session = self.sessions.get(token_hash)
        return session if session is not None and session.expires_at > now else None

    async def delete(self, token_hash: str) -> None:
        self.sessions.pop(token_hash, None)

    async def delete_for_user(self, user_id: str) -> None:
        self.sessions = {k: v for k, v in self.sessions.items() if v.user_id != user_id}


class FakeFavoriteRepository:
    def __init__(self) -> None:
        self.favorites: list[FavoriteDocument] = []

    def _find(self, user_id: str, kind: ItemKind, item_id: str) -> FavoriteDocument | None:
        return next(
            (
                f
                for f in self.favorites
                if (f.user_id, f.kind, f.item_id) == (user_id, kind, item_id)
            ),
            None,
        )

    async def add(self, document: FavoriteDocument) -> None:
        if self._find(document.user_id, document.kind, document.item_id) is None:
            self.favorites.append(document)

    async def remove(self, user_id: str, kind: ItemKind, item_id: str) -> None:
        found = self._find(user_id, kind, item_id)
        if found is not None:
            self.favorites.remove(found)

    async def list_for_user(
        self, user_id: str, kind: ItemKind | None = None
    ) -> list[FavoriteDocument]:
        rows = [
            f for f in self.favorites if f.user_id == user_id and (kind is None or f.kind == kind)
        ]
        return sorted(rows, key=lambda f: f.created_at, reverse=True)

    async def item_ids(self, user_id: str, kind: ItemKind) -> list[str]:
        return [f.item_id for f in await self.list_for_user(user_id, kind)]

    async def count(self, user_id: str) -> int:
        return len(await self.list_for_user(user_id))

    async def delete_for_user(self, user_id: str) -> None:
        self.favorites = [f for f in self.favorites if f.user_id != user_id]


class FakeReportRepository:
    def __init__(self) -> None:
        self.documents: list[ReportDocument] = []

    def _read(self, index: int) -> ReportRead:
        return ReportRead(id=f"r{index}", **self.documents[index].model_dump(exclude={"user_id"}))

    async def save(self, document: ReportDocument) -> ReportRead:
        for index, old in enumerate(self.documents):
            if document.user_id is not None and (old.user_id, old.kind, old.item_id) == (
                document.user_id,
                document.kind,
                document.item_id,
            ):
                self.documents[index] = document.model_copy(update={"created_at": old.created_at})
                return self._read(index)
        self.documents.append(document)
        return self._read(len(self.documents) - 1)

    async def list_newest(self, *, skip: int, limit: int) -> tuple[list[ReportRead], int]:
        rows = [self._read(index) for index in range(len(self.documents))]
        rows.sort(key=lambda r: r.updated_at, reverse=True)
        return rows[skip : skip + limit], len(rows)

    async def delete_for_user(self, user_id: str) -> None:
        self.documents = [d for d in self.documents if d.user_id != user_id]

    async def set_read_at(self, report_id: str, read_at: datetime | None) -> bool:
        for index, document in enumerate(self.documents):
            if report_id == f"r{index}":
                self.documents[index] = document.model_copy(update={"read_at": read_at})
                return True
        return False


class FakeScanQueryRepository:
    def __init__(self, *queries: str) -> None:
        self.rows = [
            ScanQueryRead(
                id=f"q{index}", query=query, enabled=True, created_at=_NO_DATE, updated_at=_NO_DATE
            )
            for index, query in enumerate(queries)
        ]
        self._next = len(queries)

    def _check_unused(self, query: str | None, query_id: str | None = None) -> None:
        if any(row.query == query and row.id != query_id for row in self.rows):
            raise ScanQueryExistsError("This query already exists")

    async def list_all(self) -> list[ScanQueryRead]:
        return list(self.rows)

    async def list_page(self, *, skip: int, limit: int) -> tuple[list[ScanQueryRead], int]:
        return self.rows[skip : skip + limit], len(self.rows)

    async def create(self, document: ScanQueryDocument) -> ScanQueryRead:
        self._check_unused(document.query)
        row = ScanQueryRead(id=f"q{self._next}", **document.model_dump())
        self._next += 1
        self.rows.append(row)
        return row

    async def update(self, query_id: str, fields: dict[str, Any]) -> ScanQueryRead | None:
        for index, row in enumerate(self.rows):
            if row.id == query_id:
                self._check_unused(fields.get("query"), query_id)
                self.rows[index] = row.model_copy(update=fields)
                return self.rows[index]
        return None

    async def delete(self, query_id: str) -> bool:
        before = len(self.rows)
        self.rows = [row for row in self.rows if row.id != query_id]
        return len(self.rows) < before


class FakeRateLimitRepository:
    def __init__(self) -> None:
        self.counts: Counter[str] = Counter()

    async def hit(self, key: str, *, expires_at: datetime) -> int:
        self.counts[key] += 1
        return self.counts[key]
