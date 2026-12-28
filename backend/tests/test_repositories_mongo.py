"""Repository tests against a real MongoDB (`skillverse_test`), skipped when none is reachable.

Run `docker compose up mongo` (or set MONGODB_URI) to include them.
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.core.config import Settings
from app.core.errors import ConflictError, ScanQueryExistsError, UsernameTakenError
from app.core.permissions import Role
from app.db.client import MongoDocument
from app.db.indexes import ensure_indexes
from app.models.auth import OAuthIdentity, SessionDocument, UserDocument
from app.models.catalog import (
    CatalogItemDocument,
    ItemKind,
    ItemVariant,
    ModelFamily,
    RepositoryDocument,
    Tool,
    WorkflowDetails,
)
from app.models.favorites import FavoriteDocument
from app.models.index_job import (
    IndexJobDocument,
    IndexJobStats,
    IndexJobStatus,
    QueryTrace,
    QueryTraceStatus,
    ScanProgress,
    SearchParams,
    SearchPosition,
)
from app.models.reports import ReportDocument, ReportReason
from app.models.scan_queries import ScanQueryDocument
from app.repositories.favorites import FavoriteRepository
from app.repositories.index_jobs import IndexJobRepository
from app.repositories.items import CategoryCount, ItemFilter, ItemRepository, ItemSort
from app.repositories.migrations import MigrationStateRepository
from app.repositories.rate_limits import RateLimitRepository
from app.repositories.reports import ReportRepository
from app.repositories.scan_queries import ScanQueryRepository
from app.repositories.sessions import SessionRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.repositories.users import UserRepository
from tests.test_migrations import _load_migration

NOW = datetime(2026, 12, 1, tzinfo=UTC)
TEST_DB = "skillverse_test"


@pytest.fixture
async def db() -> AsyncIterator[AsyncDatabase[MongoDocument]]:
    settings = Settings(mongodb_db_name=TEST_DB)
    client: AsyncMongoClient[MongoDocument] = AsyncMongoClient(
        settings.mongodb_uri, tz_aware=True, serverSelectionTimeoutMS=500
    )
    try:
        await client.admin.command("ping")
    except PyMongoError:
        await client.close()
        pytest.skip("MongoDB is not reachable")
    await client.drop_database(TEST_DB)
    database = client[TEST_DB]
    await ensure_indexes(database)
    try:
        yield database
    finally:
        await client.drop_database(TEST_DB)
        await client.close()


def doc(name: str, category: str, sha: str = "sha1", age: int = 0) -> CatalogItemDocument:
    at = NOW - timedelta(days=age)
    return CatalogItemDocument(
        name=name,
        description=f"{name} helps with testing",
        category=category,
        tags=["testing"],
        tool=Tool.CLAUDE_CODE,
        model_family=ModelFamily.CLAUDE,
        model="sonnet",
        frontmatter={},
        body="body",
        repo_full_name="acme/tools",
        path=f"{name}.md",
        commit_sha=sha,
        html_url="https://github.com/acme/tools",
        content_hash=name,
        model_families=[ModelFamily.CLAUDE],
        indexed_at=at,
        created_at=at,
        updated_at=at,
    )


async def test_item_repository_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.AGENT)
    await repo.upsert(doc("beta", "qa"))
    await repo.upsert(doc("alpha", "qa", age=2))
    await repo.upsert(doc("gamma", "bug-hunting"))
    await repo.upsert(doc("beta", "qa"))  # upsert by (repo_full_name, path): no duplicate

    items, total = await repo.find(ItemFilter(category="qa"), sort=ItemSort.NAME, skip=0, limit=10)
    assert [i.name for i in items] == ["alpha", "beta"]
    assert total == 2

    recent, _ = await repo.find(ItemFilter(), sort=ItemSort.RECENT, skip=0, limit=1)
    assert recent[0].name in {"beta", "gamma"}

    by_category, _ = await repo.find(
        ItemFilter(repo_full_name="acme/tools"), sort=ItemSort.CATEGORY, skip=0, limit=10
    )
    assert [i.name for i in by_category] == ["gamma", "alpha", "beta"]
    assert await repo.repository_names() == ["acme/tools"]

    searched, _ = await repo.find(ItemFilter(q="gamma"), sort=ItemSort.RELEVANCE, skip=0, limit=5)
    assert [i.name for i in searched] == ["gamma"]

    full = await repo.get(items[0].id)
    assert full is not None
    assert full.body == "body"


async def test_find_spreads_items_across_repositories(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.SKILL)
    for name in ["a", "b", "c", "d"]:
        await repo.upsert(doc(name, "qa", age=ord(name)))
    await repo.upsert(doc("z", "qa").model_copy(update={"repo_full_name": "other/repo"}))

    items, total = await repo.find(
        ItemFilter(category="qa"), sort=ItemSort.NAME, skip=0, limit=10, per_repo=2
    )
    assert [i.name for i in items] == ["a", "b", "z", "c", "d"]
    assert total == 5

    page_two, _ = await repo.find(
        ItemFilter(category="qa"), sort=ItemSort.NAME, skip=2, limit=2, per_repo=2
    )
    assert [i.name for i in page_two] == ["z", "c"]

    recent, _ = await repo.find(ItemFilter(), sort=ItemSort.RECENT, skip=0, limit=2, per_repo=1)
    assert [i.name for i in recent] == ["z", "a"]

    searched, _ = await repo.find(
        ItemFilter(q="testing"), sort=ItemSort.RELEVANCE, skip=0, limit=2, per_repo=1
    )
    assert {i.repo_full_name for i in searched} == {"acme/tools", "other/repo"}


async def test_category_counts_and_stale_removal(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.SKILL)
    await repo.upsert(doc("a", "qa").model_copy(update={"subcategory": "e2e"}))
    await repo.upsert(doc("b", "qa").model_copy(update={"subcategory": "general"}))
    await repo.upsert(doc("c", "docs", sha="old"))
    # Stored before sub-categories existed.
    await db["skills"].update_one({"name": "c"}, {"$unset": {"subcategory": ""}})

    rows, total = await repo.category_counts(ItemFilter(), skip=0, limit=10)
    assert rows == [
        CategoryCount(slug="docs", count=1, subcategories={}),
        CategoryCount(slug="qa", count=2, subcategories={"e2e": 1, "general": 1}),
    ]
    assert total == 2

    general = ItemFilter(category="qa", subcategory="general")
    items, found = await repo.find(general, sort=ItemSort.STARS_DESC, skip=0, limit=10)
    assert ([i.name for i in items], found) == (["b"], 1)

    assert await repo.delete_stale("acme/tools", "sha1") == 1
    assert await repo.count_for_repository("acme/tools") == 2
    assert await repo.get("not-an-object-id") is None


async def test_find_filters_by_repository_and_activity(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.SKILL)
    for name, owner, age in [("a", "acme/tools", 10), ("b", "acme/tools-extra", 200)]:
        await repo.upsert(
            doc(name, "qa").model_copy(
                update={"repo_full_name": owner, "last_activity_at": NOW - timedelta(days=age)}
            )
        )
    await repo.upsert(doc("c", "docs").model_copy(update={"repo_full_name": "acmeco/x"}))
    cutoff = NOW - timedelta(days=30)

    async def names(item_filter: ItemFilter, sort: ItemSort = ItemSort.NAME) -> list[str]:
        items, _ = await repo.find(item_filter, sort=sort, skip=0, limit=10)
        return [i.name for i in items]

    assert await names(ItemFilter(repository="ACME")) == ["a", "b"]
    assert await names(ItemFilter(repository="acme/tools")) == ["a"]
    assert await names(ItemFilter(updated_after=cutoff)) == ["a"]
    assert await names(ItemFilter(updated_before=cutoff)) == ["b"]
    assert await names(ItemFilter(), ItemSort.UPDATED) == ["a", "b", "c"]

    rows, _ = await repo.category_counts(ItemFilter(repository="acme"), skip=0, limit=10)
    assert [(row.slug, row.count) for row in rows] == [("qa", 2)]

    assert await repo.set_repo_stars("acme/tools", 120) == 1
    assert await repo.set_repo_stars("acme/tools", 120) == 0
    assert await names(ItemFilter(min_stars=100)) == ["a"]
    assert await names(ItemFilter(), ItemSort.STARS_DESC) == ["a", "b", "c"]
    assert await names(ItemFilter(), ItemSort.STARS_ASC) == ["b", "c", "a"]


async def test_list_names_and_set_category(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.SKILL)
    await repo.upsert(doc("a", "qa"))
    await repo.upsert(doc("b", "qa"))

    names = await repo.list_names()
    assert sorted(row[1:] for row in names) == [("a", "qa", None), ("b", "qa", None)]

    a_id = next(item_id for item_id, name, *_ in names if name == "a")
    assert await repo.set_category([a_id, "not-an-object-id"], "testing", "e2e") == 1
    assert sorted(row[1:] for row in await repo.list_names()) == [
        ("a", "testing", "e2e"),
        ("b", "qa", None),
    ]


async def test_list_paths_and_delete_many(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.AGENT)
    await repo.upsert(doc("a", "qa"))
    await repo.upsert(doc("b", "qa"))

    paths = await repo.list_paths()
    assert sorted(path for _, _, path in paths) == ["a.md", "b.md"]

    a_id = next(item_id for item_id, _, path in paths if path == "a.md")
    assert await repo.delete_many([a_id, "not-an-object-id"]) == 1
    assert [path for _, _, path in await repo.list_paths()] == ["b.md"]


async def test_repository_index_state_and_empty_cleanup(
    db: AsyncDatabase[MongoDocument],
) -> None:
    repos = SourceRepositoryRepository(db)
    await repos.upsert(
        RepositoryDocument(
            full_name="acme/tools",
            owner="acme",
            name="tools",
            description=None,
            html_url="https://github.com/acme/tools",
            default_branch="main",
            stars=1,
            language=None,
            topics=[],
            commit_sha="sha1",
            scan_queries=["path:.claude/agents"],
            skills_count=1,
            agents_count=0,
            indexed_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
    )

    assert await repos.get_index_state("acme/tools") == ("sha1", ["path:.claude/agents"])
    assert await repos.get_index_state("acme/missing") is None
    assert await repos.missing(["acme/tools", "acme/missing"]) == ["acme/missing"]

    await repos.update_counts("acme/tools", skills=0, agents=0, workflows=1)
    assert await repos.delete_empty(["acme/tools"]) == 0
    assert (await repos.get("acme/tools")).workflows_count == 1  # type: ignore[union-attr]

    await repos.update_counts("acme/tools", skills=0, agents=0, workflows=0)
    assert await repos.delete_empty(["acme/other"]) == 0
    assert await repos.delete_empty(["acme/tools"]) == 1
    assert await repos.get("acme/tools") is None


async def test_workflow_counts_migration(db: AsyncDatabase[MongoDocument]) -> None:
    """Repositories stored before workflows existed get a count of 0, so they can be pruned."""
    migration = _load_migration("0008_add_workflow_counts")
    await db["repositories"].insert_one(
        {"full_name": "acme/old", "skills_count": 0, "agents_count": 0}
    )
    await db["repositories"].create_index(
        [("skills_count", 1), ("agents_count", 1)], name=migration.OLD_COUNTS_INDEX
    )

    await migration.migrate(db)
    await migration.migrate(db)  # idempotent

    document = await db["repositories"].find_one({"full_name": "acme/old"})
    assert document is not None and document["workflows_count"] == 0
    names = {index["name"] async for index in await db["repositories"].list_indexes()}
    assert migration.OLD_COUNTS_INDEX not in names
    assert await SourceRepositoryRepository(db).delete_empty(["acme/old"]) == 1


async def test_grouping_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    from app.services.grouping import regroup

    repo = ItemRepository(db, ItemKind.SKILL)
    await repo.upsert(doc("a11y", "qa").model_copy(update={"path": ".claude/a11y/SKILL.md"}))
    await repo.upsert(
        doc("a11y", "qa").model_copy(update={"path": ".cursor/a11y/SKILL.md", "tool": Tool.CURSOR})
    )

    await regroup({ItemKind.SKILL: repo}, "acme/tools")

    items, total = await repo.find(ItemFilter(), sort=ItemSort.NAME, skip=0, limit=10)
    assert total == 1
    assert [v.path for v in items[0].variants] == [".claude/a11y/SKILL.md", ".cursor/a11y/SKILL.md"]
    assert await repo.count_for_repository("acme/tools") == 1
    assert len(await repo.list_variants("acme/tools")) == 2


async def test_file_activity_backfill_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.SKILL)
    dated = NOW - timedelta(days=200)
    await repo.upsert(doc("pdf", "qa").model_copy(update={"blob_sha": "b1"}))
    await repo.upsert(
        doc("csv", "qa").model_copy(update={"blob_sha": "b2", "last_commit_at": dated})
    )

    activity = await repo.file_activity("acme/tools")
    assert activity["csv.md"].blob_sha == "b2"
    assert activity["csv.md"].last_commit_at == dated
    [missing] = await repo.list_missing_activity("acme/tools")
    assert missing.path == "pdf.md"

    await repo.set_last_commit_at(missing.item_id, dated)

    assert await repo.list_missing_activity("acme/tools") == []
    [variant] = [v for v in await repo.list_variants("acme/tools") if v.item_id == missing.item_id]
    assert variant.variant.last_commit_at == dated


async def test_migration_lock_admits_one_owner_until_it_expires(
    db: AsyncDatabase[MongoDocument],
) -> None:
    store = MigrationStateRepository(db)
    lease = timedelta(minutes=15)

    assert await store.try_acquire_lock("a", now=NOW, lease=lease)
    assert not await store.try_acquire_lock("b", now=NOW + timedelta(minutes=1), lease=lease)
    # An expired lease (e.g. its process was killed) can be taken over.
    assert await store.try_acquire_lock("b", now=NOW + timedelta(minutes=16), lease=lease)

    await store.release_lock("a")  # not the owner any more: no effect
    assert not await store.try_acquire_lock("c", now=NOW + timedelta(minutes=17), lease=lease)
    await store.release_lock("b")
    assert await store.try_acquire_lock("c", now=NOW + timedelta(minutes=17), lease=lease)


async def test_applied_migrations_are_recorded_once(db: AsyncDatabase[MongoDocument]) -> None:
    store = MigrationStateRepository(db)

    await store.mark_applied("0001_a", applied_at=NOW)
    await store.mark_applied("0001_a", applied_at=NOW + timedelta(days=1))

    assert await store.applied_names() == {"0001_a"}


async def test_last_finished_index_job_skips_failed_and_running(
    db: AsyncDatabase[MongoDocument],
) -> None:
    jobs = IndexJobRepository(db)
    wanted = [IndexJobStatus.SUCCEEDED, IndexJobStatus.PARTIAL]
    assert await jobs.find_last_finished(wanted) is None

    for hours, status in [(1, IndexJobStatus.SUCCEEDED), (2, IndexJobStatus.PARTIAL)]:
        started = NOW + timedelta(hours=hours)
        job_id = await jobs.create(
            IndexJobDocument(
                status=IndexJobStatus.RUNNING,
                queries=[],
                stats=IndexJobStats(),
                started_at=started,
                created_at=started,
                updated_at=started,
            )
        )
        await jobs.finish(
            job_id,
            status=status,
            stats=IndexJobStats(),
            progress=ScanProgress(),
            error=None,
            finished_at=started + timedelta(minutes=5),
        )
    failed_at = NOW + timedelta(hours=3)
    await jobs.create(
        IndexJobDocument(
            status=IndexJobStatus.FAILED,
            queries=[],
            stats=IndexJobStats(),
            started_at=failed_at,
            finished_at=failed_at,
            created_at=failed_at,
            updated_at=failed_at,
        )
    )
    running_at = NOW + timedelta(hours=4)
    await jobs.create(
        IndexJobDocument(
            status=IndexJobStatus.RUNNING,
            queries=[],
            stats=IndexJobStats(),
            started_at=running_at,
            created_at=running_at,
            updated_at=running_at,
        )
    )

    last = await jobs.find_last_finished(wanted)

    assert last is not None
    assert last.status is IndexJobStatus.PARTIAL
    assert last.finished_at == NOW + timedelta(hours=2, minutes=5)


async def test_index_jobs_are_listed_newest_first(db: AsyncDatabase[MongoDocument]) -> None:
    jobs = IndexJobRepository(db)
    assert await jobs.list_newest(skip=0, limit=10) == ([], 0)
    params = SearchParams(queries=["filename:SKILL.md"], start_page=None, pages=2, page_size=50)
    ids = [
        await jobs.create(
            IndexJobDocument(
                status=IndexJobStatus.RUNNING,
                queries=["filename:SKILL.md"],
                search_params=params,
                stats=IndexJobStats(repositories_found=hours),
                progress=ScanProgress(pending_repositories=["acme/tools"] * hours),
                started_at=NOW + timedelta(hours=hours),
                created_at=NOW,
                updated_at=NOW,
            )
        )
        for hours in range(3)
    ]
    # Stored before scans kept their progress, traces and parameters.
    await db["index_jobs"].update_many(
        {"stats.repositories_found": 1},
        {"$unset": {"progress": 1, "query_traces": 1, "search_params": 1}},
    )
    trace = QueryTrace(
        query="path:.github/workflows extension:md",
        status=QueryTraceStatus.RUNNING,
        started_at=NOW,
    )
    await jobs.save_query_traces(ids[2], [trace])

    listed, total = await jobs.list_newest(skip=0, limit=2)

    assert total == 3
    assert [j.id for j in listed] == [ids[2], ids[1]]
    assert [j.repositories_pending for j in listed] == [2, 0]
    assert [j.query_traces for j in listed] == [[trace], []]
    assert [j.search_params for j in listed] == [params, None]
    assert listed[0].stats.repositories_found == 2
    assert listed[0].started_at == NOW + timedelta(hours=2)
    assert listed[0].finished_at is None
    assert [j.id for j in (await jobs.list_newest(skip=2, limit=2))[0]] == [ids[0]]


async def test_running_index_jobs_are_found_by_their_start(
    db: AsyncDatabase[MongoDocument],
) -> None:
    jobs = IndexJobRepository(db)
    assert not await jobs.has_running_since(NOW)
    for status, hours in [(IndexJobStatus.RUNNING, 1), (IndexJobStatus.SUCCEEDED, 2)]:
        await jobs.create(
            IndexJobDocument(
                status=status,
                queries=[],
                stats=IndexJobStats(),
                started_at=NOW + timedelta(hours=hours),
                created_at=NOW,
                updated_at=NOW,
            )
        )

    assert await jobs.has_running_since(NOW)
    assert not await jobs.has_running_since(NOW + timedelta(hours=1))


async def test_last_scan_progress_round_trips(db: AsyncDatabase[MongoDocument]) -> None:
    jobs = IndexJobRepository(db)
    assert await jobs.find_last_progress() == ScanProgress()

    # Finished before scans kept their progress.
    await db["index_jobs"].insert_one({"status": "succeeded", "finished_at": NOW})
    assert await jobs.find_last_progress() == ScanProgress()

    progress = ScanProgress(
        positions=[SearchPosition(query="path:.claude/agents", offset=150)],
        pending_repositories=["acme/tools"],
    )
    running = IndexJobDocument(
        status=IndexJobStatus.RUNNING,
        queries=[],
        stats=IndexJobStats(),
        started_at=NOW,
        created_at=NOW,
        updated_at=NOW,
    )
    job_id = await jobs.create(running)
    await jobs.finish(
        job_id,
        status=IndexJobStatus.FAILED,
        stats=IndexJobStats(),
        progress=progress,
        error="boom",
        finished_at=NOW + timedelta(hours=1),
    )
    await jobs.create(running)

    assert await jobs.find_last_progress() == progress


async def test_workflow_details_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.WORKFLOW)
    details = WorkflowDetails(
        triggers=["schedule"], schedules=["daily"], engine="claude", permissions={"all": "read-all"}
    )
    await repo.upsert(
        CatalogItemDocument(
            name="Daily report",
            description="",
            category="reporting",
            tags=[],
            tool=Tool.GITHUB_AGENTIC_WORKFLOWS,
            model_family=ModelFamily.CLAUDE,
            model="claude",
            frontmatter={"on": "daily"},
            body="Report.",
            workflow=details,
            repo_full_name="acme/tools",
            path=".github/workflows/daily-report.md",
            commit_sha="sha1",
            html_url="https://github.com/acme/tools/blob/sha1/.github/workflows/daily-report.md",
            content_hash="h",
            indexed_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
    )

    items, total = await repo.find(ItemFilter(), sort=ItemSort.NAME, skip=0, limit=10)

    assert total == 1 and items[0].workflow == details
    assert (await repo.get(items[0].id)).workflow == details  # type: ignore[union-attr]
    assert await db["workflows"].count_documents({}) == 1


async def test_item_stats_count_primary_items(db: AsyncDatabase[MongoDocument]) -> None:
    agents = ItemRepository(db, ItemKind.AGENT)
    fresh = doc("fresh", "testing").model_copy(
        update={
            "last_activity_at": NOW - timedelta(days=2),
            "model_families": [ModelFamily.CLAUDE, ModelFamily.GPT],
            "variants": [
                ItemVariant(
                    path=f"{folder}/fresh.md",
                    html_url="https://github.com/acme/tools",
                    tool=tool,
                    model_family=ModelFamily.CLAUDE,
                    model=None,
                )
                for folder, tool in [
                    (".claude/agents", Tool.CLAUDE_CODE),
                    (".codex/agents", Tool.CODEX),
                    (".claude/old", Tool.CLAUDE_CODE),
                ]
            ],
        }
    )
    await agents.upsert(fresh)
    await agents.upsert(doc("old", "docs").model_copy(update={"last_activity_at": NOW}))
    await agents.upsert(doc("copy", "testing").model_copy(update={"is_primary": False}))

    stats = await agents.stats([NOW - timedelta(days=7), NOW - timedelta(days=1)])

    assert stats.total == 2
    assert stats.categories == {"testing": 1, "docs": 1}
    assert stats.model_families == {"claude": 2, "gpt": 1}
    assert stats.tools == {"claude-code": 2, "codex": 1}
    assert stats.engines == {}
    assert stats.updated_since == [2, 1]
    # NOW (2026-12-01) is a Tuesday: its week starts on Monday 2026-11-30.
    assert stats.added_by_week == {datetime(2026, 11, 30, tzinfo=UTC): 2}

    workflows = ItemRepository(db, ItemKind.WORKFLOW)
    await workflows.upsert(doc("triage", "triage").model_copy(update={"workflow": None}))
    await workflows.upsert(
        doc("docs", "docs").model_copy(update={"workflow": WorkflowDetails(engine="claude")})
    )
    workflow_stats = await workflows.stats([])
    assert workflow_stats.engines == {None: 1, "claude": 1}
    assert workflow_stats.updated_since == []

    empty = await ItemRepository(db, ItemKind.SKILL).stats([NOW])
    assert empty.total == 0
    assert empty.updated_since == [0]


async def test_repository_summary_and_most_starred(db: AsyncDatabase[MongoDocument]) -> None:
    repos = SourceRepositoryRepository(db)
    for full_name, stars, language, agents in [
        ("acme/tools", 50, "Python", 3),
        ("acme/web", 900, "TypeScript", 1),
        ("solo/agent", 7, "Python", 1),
        ("solo/notes", 0, None, 0),
    ]:
        owner, name = full_name.split("/")
        await repos.upsert(
            RepositoryDocument(
                full_name=full_name,
                owner=owner,
                name=name,
                description=None,
                html_url=f"https://github.com/{full_name}",
                default_branch="main",
                stars=stars,
                language=language,
                topics=[],
                commit_sha="sha1",
                skills_count=0,
                agents_count=agents,
                indexed_at=NOW,
                created_at=NOW,
                updated_at=NOW,
            )
        )

    summary = await repos.summary(limit=2)
    assert (summary.total, summary.owners, summary.stars) == (4, 2, 957)
    assert summary.languages == [("Python", 2), ("TypeScript", 1)]
    assert [r.full_name for r in summary.largest] == ["acme/tools", "acme/web"]
    assert summary.largest[0].agents_count == 3
    assert summary.added_by_week == {datetime(2026, 11, 30, tzinfo=UTC): 4}

    starred = await repos.most_starred(3)
    assert [r.full_name for r in starred] == ["acme/web", "acme/tools", "solo/agent"]


def user_doc(username: str, *identities: tuple[str, str]) -> UserDocument:
    return UserDocument(
        username=username,
        username_key=username.lower(),
        password_hash="scrypt$hash" if not identities else None,
        identities=[
            OAuthIdentity(provider=provider, subject=subject, linked_at=NOW)
            for provider, subject in identities
        ],
        created_at=NOW,
        updated_at=NOW,
    )


async def test_users_are_unique_by_username_and_identity(
    db: AsyncDatabase[MongoDocument],
) -> None:
    users = UserRepository(db)
    ada = await users.create(user_doc("Ada"))
    # Password-only accounts have no identities: they must not collide on the identity index.
    await users.create(user_doc("bob"))
    google = await users.create(user_doc("carol", ("google", "123")))

    with pytest.raises(UsernameTakenError):
        await users.create(user_doc("ADA"))
    with pytest.raises(ConflictError):
        await users.create(user_doc("dave", ("google", "123")))
    assert (await users.find_by_username("ada")) == ada
    assert (await users.get(ada.id)) == ada
    assert await users.get("not-an-object-id") is None
    assert (await users.find_by_identity("google", "123")) == google
    assert await users.find_by_identity("github", "123") is None


async def test_record_login_updates_profile(db: AsyncDatabase[MongoDocument]) -> None:
    users = UserRepository(db)
    user = await users.create(user_doc("ada", ("google", "1")))
    later = NOW + timedelta(days=1)

    updated = await users.record_login(user.id, at=later, avatar_url="https://img.example/a")

    assert updated is not None
    assert updated.last_login_at == later
    assert updated.avatar_url == "https://img.example/a"
    assert updated.display_name is None


async def test_set_role(db: AsyncDatabase[MongoDocument]) -> None:
    users = UserRepository(db)
    ada = await users.create(user_doc("Ada"))
    later = NOW + timedelta(days=1)

    updated = await users.set_role("ADA", Role.ADMIN, at=later)

    assert ada.role is Role.USER
    assert updated is not None and updated.role is Role.ADMIN
    assert updated.updated_at == later
    assert await users.get(ada.id) == updated
    assert await users.set_role("nobody", Role.ADMIN, at=later) is None


async def test_user_roles_migration(db: AsyncDatabase[MongoDocument]) -> None:
    """Accounts created before roles existed become normal users; admins stay admins."""
    migration = _load_migration("0009_add_user_roles")
    users = UserRepository(db)
    await users.create(user_doc("ada"))
    await users.set_role("ada", Role.ADMIN, at=NOW)
    old = user_doc("bob").model_dump(exclude={"role"})
    await db["users"].insert_one(old)

    await migration.migrate(db)
    await migration.migrate(db)  # idempotent

    roles = {doc["username"]: doc["role"] async for doc in db["users"].find()}
    assert roles == {"ada": "admin", "bob": "user"}


async def test_sessions_are_found_until_they_expire(db: AsyncDatabase[MongoDocument]) -> None:
    sessions = SessionRepository(db)
    await sessions.create(
        SessionDocument(
            token_hash="h1",  # noqa: S106
            user_id="u1",
            created_at=NOW,
            expires_at=NOW + timedelta(days=1),
        )
    )

    assert (await sessions.find_active("h1", now=NOW)) is not None
    assert await sessions.find_active("h1", now=NOW + timedelta(days=2)) is None
    await sessions.delete("h1")
    assert await sessions.find_active("h1", now=NOW) is None


async def test_deleting_a_user_and_their_sessions(db: AsyncDatabase[MongoDocument]) -> None:
    users = UserRepository(db)
    sessions = SessionRepository(db)
    ada = await users.create(user_doc("ada"))
    bob = await users.create(user_doc("bob"))
    for token_hash, user_id in [("a1", ada.id), ("a2", ada.id), ("b1", bob.id)]:
        await sessions.create(
            SessionDocument(
                token_hash=token_hash,
                user_id=user_id,
                created_at=NOW,
                expires_at=NOW + timedelta(days=1),
            )
        )

    await sessions.delete_for_user(ada.id)
    await users.delete(ada.id)

    assert await users.get(ada.id) is None
    assert await users.get(bob.id) is not None
    assert await sessions.find_active("a1", now=NOW) is None
    assert await sessions.find_active("a2", now=NOW) is None
    assert await sessions.find_active("b1", now=NOW) is not None


async def test_favorites_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    repo = FavoriteRepository(db)

    def favorite(kind: ItemKind, item_id: str, minutes: int, user: str = "u1") -> FavoriteDocument:
        return FavoriteDocument(
            user_id=user, kind=kind, item_id=item_id, created_at=NOW + timedelta(minutes=minutes)
        )

    await repo.add(favorite(ItemKind.AGENT, "a1", 1))
    await repo.add(favorite(ItemKind.SKILL, "s1", 2))
    await repo.add(favorite(ItemKind.AGENT, "a2", 3))
    # Saving again keeps one favorite, with its first time.
    await repo.add(favorite(ItemKind.AGENT, "a1", 9))
    await repo.add(favorite(ItemKind.AGENT, "a1", 1, user="u2"))

    listed = await repo.list_for_user("u1")
    assert [(f.kind, f.item_id) for f in listed] == [
        (ItemKind.AGENT, "a2"),
        (ItemKind.SKILL, "s1"),
        (ItemKind.AGENT, "a1"),
    ]
    assert listed[2].created_at == NOW + timedelta(minutes=1)
    agents = await repo.list_for_user("u1", ItemKind.AGENT)
    assert [f.item_id for f in agents] == ["a2", "a1"]
    assert sorted(await repo.item_ids("u1", ItemKind.AGENT)) == ["a1", "a2"]
    assert await repo.count("u1") == 3

    await repo.remove("u1", ItemKind.AGENT, "a2")
    await repo.remove("u1", ItemKind.AGENT, "missing")
    assert await repo.item_ids("u1", ItemKind.AGENT) == ["a1"]

    await repo.delete_for_user("u1")
    assert await repo.count("u1") == 0
    assert await repo.count("u2") == 1


async def test_reports_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ReportRepository(db)

    def report(
        user: str | None,
        kind: ItemKind,
        minutes: int,
        reason: ReportReason,
        message: str | None = None,
    ) -> ReportDocument:
        at = NOW + timedelta(minutes=minutes)
        return ReportDocument(
            user_id=user,
            kind=kind,
            item_id="i1",
            item_name="pdf",
            repo_full_name="acme/tools",
            reason=reason,
            message=message,
            created_at=at,
            updated_at=at,
        )

    first = await repo.save(report("u1", ItemKind.SKILL, 1, ReportReason.BROKEN, "Fails"))
    await repo.save(report("u1", ItemKind.AGENT, 2, ReportReason.COPYRIGHT))
    await repo.save(report("u2", ItemKind.SKILL, 3, ReportReason.MISLEADING))
    assert await repo.set_read_at(first.id, NOW)
    assert (await repo.list_newest(skip=2, limit=1))[0][0].read_at == NOW
    # Reporting the same item again replaces the report, unread, and keeps its first time.
    again = await repo.save(report("u1", ItemKind.SKILL, 4, ReportReason.MALICIOUS))

    assert again.id == first.id
    assert (again.reason, again.message, again.read_at) == (ReportReason.MALICIOUS, None, None)
    assert await repo.set_read_at(again.id, None)
    assert not await repo.set_read_at("0" * 24, NOW)
    assert not await repo.set_read_at("not-an-id", NOW)
    assert again.created_at == NOW + timedelta(minutes=1)
    assert again.updated_at == NOW + timedelta(minutes=4)

    page, total = await repo.list_newest(skip=0, limit=2)
    assert total == 3
    assert [r.reason for r in page] == [ReportReason.MALICIOUS, ReportReason.MISLEADING]
    rest, _ = await repo.list_newest(skip=2, limit=2)
    assert [r.kind for r in rest] == [ItemKind.AGENT]

    # Anonymous reports on the same item are all kept.
    for minutes in (5, 6):
        anonymous = await repo.save(report(None, ItemKind.SKILL, minutes, ReportReason.BROKEN))
        assert anonymous.message is None

    await repo.delete_for_user("u1")
    left, total = await repo.list_newest(skip=0, limit=10)
    assert total == 3
    assert [r.reason for r in left] == [
        ReportReason.BROKEN,
        ReportReason.BROKEN,
        ReportReason.MISLEADING,
    ]
    assert left[0].message is None


async def test_rate_limits_count_each_key(db: AsyncDatabase[MongoDocument]) -> None:
    repo = RateLimitRepository(db)
    # Far ahead, so MongoDB does not delete the counters during the test.
    expires_at = datetime.now(UTC) + timedelta(hours=1)

    counts = [await repo.hit("a", expires_at=expires_at) for _ in range(3)]

    assert counts == [1, 2, 3]
    assert await repo.hit("b", expires_at=expires_at) == 1


async def test_find_and_get_many_by_item_ids(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.AGENT)
    for name in ["alpha", "beta", "gamma"]:
        await repo.upsert(doc(name, "qa"))
    everything, _ = await repo.find(ItemFilter(), sort=ItemSort.NAME, skip=0, limit=10)
    ids = {item.name: item.id for item in everything}

    picked, total = await repo.find(
        ItemFilter(item_ids=(ids["gamma"], ids["alpha"], "not-an-id")),
        sort=ItemSort.NAME,
        skip=0,
        limit=10,
    )
    assert [i.name for i in picked] == ["alpha", "gamma"]
    assert total == 2
    none, total = await repo.find(ItemFilter(item_ids=()), sort=ItemSort.NAME, skip=0, limit=10)
    assert (none, total) == ([], 0)
    counts, _ = await repo.category_counts(ItemFilter(item_ids=(ids["beta"],)), skip=0, limit=10)
    assert [(row.slug, row.count) for row in counts] == [("qa", 1)]

    found = await repo.get_many([ids["beta"], "000000000000000000000000", "bad"])
    assert list(found) == [ids["beta"]]
    assert found[ids["beta"]].name == "beta"
    assert await repo.get_many(["bad"]) == {}


async def test_scan_queries_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ScanQueryRepository(db)

    def query(text: str) -> ScanQueryDocument:
        return ScanQueryDocument(query=text, created_at=NOW, updated_at=NOW)

    skills = await repo.create(query("filename:SKILL.md"))
    agents = await repo.create(query("path:.claude/agents"))
    with pytest.raises(ScanQueryExistsError):
        await repo.create(query("filename:SKILL.md"))
    with pytest.raises(ScanQueryExistsError):
        await repo.update(agents.id, {"query": "filename:SKILL.md"})

    disabled = await repo.update(skills.id, {"enabled": False})
    assert disabled == skills.model_copy(update={"enabled": False})
    # A change does not move a query: scans rely on the order.
    assert await repo.list_all() == [disabled, agents]
    assert await repo.list_page(skip=1, limit=1) == ([agents], 2)

    assert await repo.delete(skills.id)
    assert not await repo.delete(skills.id)
    assert not await repo.delete("not-an-id")
    assert await repo.update(skills.id, {"enabled": True}) is None
    assert await repo.update("not-an-id", {"enabled": True}) is None
    assert await repo.list_all() == [agents]


async def test_scan_query_migration_keeps_the_configured_queries(
    db: AsyncDatabase[MongoDocument], monkeypatch: pytest.MonkeyPatch
) -> None:
    migration = _load_migration("0011_store_scan_queries")
    monkeypatch.setenv("GITHUB_SCAN_QUERIES", "filename:SKILL.md, path:antigravity/agents")
    await migration.migrate(db)
    repo = ScanQueryRepository(db)
    first, second = await repo.list_all()
    assert (first.query, second.query) == ("filename:SKILL.md", "path:antigravity/agents")
    assert first.enabled
    await repo.update(first.id, {"enabled": False})

    await migration.migrate(db)

    assert [q.enabled for q in await repo.list_all()] == [False, True]


async def test_scan_query_migration_stores_the_default_queries(
    db: AsyncDatabase[MongoDocument], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("GITHUB_SCAN_QUERIES", "")

    await _load_migration("0011_store_scan_queries").migrate(db)

    assert [q.query for q in await ScanQueryRepository(db).list_all()] == [
        "path:.claude/agents",
        "filename:SKILL.md",
        "path:.github/workflows extension:md",
    ]


async def test_migration_names_the_queries_of_past_scans(db: AsyncDatabase[MongoDocument]) -> None:
    await db["index_jobs"].insert_many(
        [
            {"_id": 1, "queries": ["q0", "q2"], "search_params": {"queries": [0, 2], "pages": 2}},
            {"_id": 2, "queries": ["q0", "q1"], "search_params": {"queries": None, "pages": 2}},
            {"_id": 3, "queries": ["q0"]},
        ]
    )
    migration = _load_migration("0012_name_queries_in_scan_parameters")

    for _ in range(2):
        await migration.migrate(db)
        stored = [job async for job in db["index_jobs"].find(sort=[("_id", 1)])]
        assert [job.get("search_params") for job in stored] == [
            {"queries": ["q0", "q2"], "pages": 2},
            {"queries": None, "pages": 2},
            None,
        ]
