import hashlib
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx

from app.integrations.github.client import GitHubClient
from app.models.catalog import ItemKind, ModelFamily, Tool
from app.models.index_job import IndexJobStatus, QueryTrace, QueryTraceStatus, SearchParams
from app.repositories.items import ItemFilter, ItemSort
from app.services import indexer as indexer_module
from app.services.indexer import IndexerOptions, IndexerService
from tests.fakes import FakeIndexJobRepository, FakeItemRepository, FakeSourceRepositoryRepository

BASE = "https://api.github.test"
NOW = datetime(2026, 12, 1, tzinfo=UTC)

AGENT = "---\nname: bug-hunter\ndescription: Finds bugs.\ncategory: QA\n---\nHunt bugs."
SKILL = "---\nname: pdf\ndescription: Edit PDFs.\n---\nUse pypdf."


class World:
    def __init__(self) -> None:
        self.items = {kind: FakeItemRepository(kind) for kind in ItemKind}
        self.repositories = FakeSourceRepositoryRepository()
        self.jobs = FakeIndexJobRepository()

    def indexer(
        self, clock: Callable[[], datetime] = lambda: NOW, **options: Any
    ) -> IndexerService:
        async def no_sleep(_: float) -> None:
            return None

        http = GitHubClient.create_http_client(BASE, "token")
        defaults: dict[str, Any] = {
            "queries": ["path:.claude/agents", "filename:SKILL.md"],
            "search_max_pages": 3,
            "max_repositories": 50,
            "max_file_bytes": 1_000,
        }
        return IndexerService(
            github=GitHubClient(http, sleep=no_sleep),
            items=self.items,  # type: ignore[arg-type]
            repositories=self.repositories,  # type: ignore[arg-type]
            jobs=self.jobs,  # type: ignore[arg-type]
            options=IndexerOptions(**{**defaults, **options}),
            clock=clock,
        )


@pytest.fixture
def world() -> World:
    return World()


def mock_search(*repos: tuple[str, bool], total: int | None = None) -> respx.Route:
    items = [
        {"path": ".claude/agents/a.md", "repository": {"full_name": name, "private": private}}
        for name, private in repos
    ]
    return respx.get(f"{BASE}/search/code").mock(
        return_value=httpx.Response(
            200, json={"total_count": total if total is not None else len(items), "items": items}
        )
    )


DEFAULT_COMMIT_DATE = "2026-11-01T10:00:00Z"


def blob_sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:40]


def mock_repository(
    full_name: str, sha: str, files: dict[str, str], dates: dict[str, str] | None = None
) -> respx.Route:
    """Mock a repository at commit `sha`; returns the route of the last-commit lookups."""
    owner, name = full_name.split("/")
    respx.get(f"{BASE}/repos/{full_name}").mock(
        return_value=httpx.Response(
            200,
            json={
                "full_name": full_name,
                "name": name,
                "owner": {"login": owner},
                "private": False,
                "html_url": f"https://github.com/{full_name}",
                "description": "Demo",
                "default_branch": "main",
                "stargazers_count": 42,
                "language": "Python",
                "topics": ["claude"],
            },
        )
    )
    respx.get(f"{BASE}/repos/{full_name}/branches/main").mock(
        return_value=httpx.Response(200, json={"name": "main", "commit": {"sha": sha}})
    )
    tree: list[dict[str, Any]] = [
        {"path": path, "type": "blob", "sha": blob_sha(text), "size": len(text)}
        for path, text in files.items()
    ]
    tree.append({"path": ".claude/agents", "type": "tree"})
    respx.get(f"{BASE}/repos/{full_name}/git/trees/{sha}").mock(
        return_value=httpx.Response(200, json={"sha": sha, "tree": tree})
    )
    for path, text in files.items():
        respx.get(f"{BASE}/repos/{full_name}/contents/{path}").mock(
            return_value=httpx.Response(200, text=text)
        )

    def last_commit(request: httpx.Request) -> httpx.Response:
        date = (dates or {}).get(request.url.params["path"], DEFAULT_COMMIT_DATE)
        commit = {"sha": "c1", "commit": {"committer": {"date": date}}}
        return httpx.Response(200, json=[commit])

    return respx.get(f"{BASE}/repos/{full_name}/commits").mock(side_effect=last_commit)


@respx.mock
async def test_scan_indexes_skills_and_agents(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository(
        "acme/tools",
        "sha1",
        {
            ".claude/agents/bug-hunter.md": AGENT,
            "skills/pdf/SKILL.md": SKILL,
            "README.md": "# Readme",
        },
    )

    status = await world.indexer().run()

    assert status is IndexJobStatus.SUCCEEDED
    [agent] = world.items[ItemKind.AGENT].documents.values()
    assert agent.name == "bug-hunter"
    assert agent.category == "debugging"
    assert agent.tool == Tool.CLAUDE_CODE
    assert agent.model_family == ModelFamily.CLAUDE
    assert agent.commit_sha == "sha1"
    assert agent.repo_stars == 42
    assert agent.html_url == "https://github.com/acme/tools/blob/sha1/.claude/agents/bug-hunter.md"
    [skill] = world.items[ItemKind.SKILL].documents.values()
    assert skill.name == "pdf"
    repo = world.repositories.documents["acme/tools"]
    assert (repo.skills_count, repo.agents_count, repo.stars) == (1, 1, 42)
    [job] = world.jobs.jobs.values()
    assert job.status is IndexJobStatus.SUCCEEDED
    assert job.stats.items_upserted == 2
    assert job.finished_at == NOW


@respx.mock
async def test_private_search_results_are_ignored(world: World) -> None:
    mock_search(("acme/secret", True))

    assert await world.indexer().discover_repositories() == []


@respx.mock
async def test_discovery_deduplicates_and_caps(world: World) -> None:
    mock_search(("a/one", False), ("a/one", False), ("a/two", False), ("a/three", False))

    assert await world.indexer(max_repositories=2).discover_repositories() == ["a/one", "a/two"]


@respx.mock
async def test_discovery_pages_until_results_run_out(world: World) -> None:
    route = mock_search(("a/one", False), total=250)

    await world.indexer(
        queries=["path:.claude/agents"], search_max_pages=10
    ).discover_repositories()

    assert route.call_count == 5


@respx.mock
async def test_unchanged_repository_is_skipped(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    await world.indexer().run()
    tree_route = respx.get(f"{BASE}/repos/acme/tools/git/trees/sha1")
    calls_before = tree_route.call_count

    await world.indexer().run()

    assert tree_route.call_count == calls_before
    job = world.jobs.jobs["2"]
    assert job.stats.repositories_unchanged == 1


@respx.mock
async def test_deleted_files_are_removed_on_rescan(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository(
        "acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL, "skills/old/SKILL.md": SKILL}
    )
    await world.indexer().run()

    mock_repository("acme/tools", "sha2", {"skills/pdf/SKILL.md": SKILL})
    await world.indexer().run()

    paths = [d.path for d in world.items[ItemKind.SKILL].documents.values()]
    assert paths == ["skills/pdf/SKILL.md"]
    assert world.repositories.documents["acme/tools"].skills_count == 1


@respx.mock
async def test_oversized_files_are_skipped(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/big/SKILL.md": SKILL + "x" * 2_000})

    await world.indexer().run()

    assert world.items[ItemKind.SKILL].documents == {}


@respx.mock
async def test_failing_repository_does_not_stop_the_scan(world: World) -> None:
    mock_search(("acme/broken", False), ("acme/tools", False))
    respx.get(f"{BASE}/repos/acme/broken").mock(return_value=httpx.Response(500))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})

    status = await world.indexer().run()

    assert status is IndexJobStatus.PARTIAL
    assert world.jobs.jobs["1"].stats.repositories_failed == 1
    assert len(world.items[ItemKind.SKILL].documents) == 1


@respx.mock
async def test_rate_limit_ends_the_scan_as_partial(world: World) -> None:
    respx.get(f"{BASE}/search/code").mock(
        return_value=httpx.Response(
            403, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "99999999999"}
        )
    )

    status = await world.indexer().run()

    assert status is IndexJobStatus.PARTIAL
    assert world.jobs.jobs["1"].error is not None


@respx.mock
async def test_search_failure_fails_the_scan(world: World) -> None:
    respx.get(f"{BASE}/search/code").mock(return_value=httpx.Response(422))

    assert await world.indexer().run() is IndexJobStatus.FAILED


@respx.mock
async def test_time_budget_ends_the_scan_as_partial(world: World) -> None:
    mock_search(("acme/tools", False), ("acme/other", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    other_route = respx.get(f"{BASE}/repos/acme/other")
    ticks = iter(range(100))

    def clock() -> datetime:
        # Every reading of the clock moves time forward by one minute.
        return NOW + timedelta(minutes=next(ticks))

    status = await world.indexer(clock=clock, time_budget_seconds=500).run()

    assert status is IndexJobStatus.PARTIAL
    job = world.jobs.jobs["1"]
    assert job.error == "time budget exhausted"
    assert job.stats.repositories_indexed == 1
    assert not other_route.called


@respx.mock
async def test_only_files_matching_the_queries_are_indexed(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository(
        "acme/tools",
        "sha1",
        {
            ".claude/agents/bug-hunter.md": AGENT,
            "agents/other.md": AGENT,
            "skills/pdf/SKILL.md": SKILL,
        },
    )

    await world.indexer(queries=["path:.claude/agents"]).run()

    assert [d.path for d in world.items[ItemKind.AGENT].documents.values()] == [
        ".claude/agents/bug-hunter.md"
    ]
    assert world.items[ItemKind.SKILL].documents == {}
    assert world.repositories.documents["acme/tools"].skills_count == 0


@respx.mock
async def test_changing_the_queries_reindexes_and_prunes(world: World) -> None:
    mock_search(("acme/tools", False), ("acme/skills-only", False))
    mock_repository(
        "acme/tools",
        "sha1",
        {".claude/agents/bug-hunter.md": AGENT, "skills/pdf/SKILL.md": SKILL},
    )
    mock_repository("acme/skills-only", "sha9", {"skills/csv/SKILL.md": SKILL})
    await world.indexer(queries=["path:.claude/agents", "filename:SKILL.md"]).run()
    assert len(world.items[ItemKind.SKILL].documents) == 2

    mock_search(("acme/tools", False))
    await world.indexer(queries=["path:.claude/agents"]).run()

    assert world.items[ItemKind.SKILL].documents == {}
    assert len(world.items[ItemKind.AGENT].documents) == 1
    assert world.repositories.documents["acme/tools"].skills_count == 0
    assert world.repositories.documents["acme/tools"].scan_queries == ["path:.claude/agents"]
    # A repository left with no items is removed from the catalog.
    assert "acme/skills-only" not in world.repositories.documents
    job = world.jobs.jobs["2"]
    assert job.stats.items_removed == 2
    assert job.stats.repositories_indexed == 1


@respx.mock
async def test_identical_copies_in_tool_folders_are_listed_once(world: World) -> None:
    mock_search(("acme/tools", False))
    cursor_copy = SKILL.replace(
        "description: Edit PDFs.", "description: Edit PDFs.\nglobs: '**/*.pdf'"
    )
    mock_repository(
        "acme/tools",
        "sha1",
        {
            ".claude/skills/pdf/SKILL.md": SKILL,
            ".cursor/skills/pdf/SKILL.md": cursor_copy,
            ".opencode/skills/pdf/SKILL.md": SKILL,
            ".claude/skills/csv/SKILL.md": SKILL.replace("Use pypdf.", "Use csv."),
        },
    )

    await world.indexer(queries=["filename:SKILL.md"]).run()

    skills = world.items[ItemKind.SKILL]
    page, total = await skills.find(ItemFilter(), sort=ItemSort.NAME, skip=0, limit=10)
    assert total == 2
    pdf = next(item for item in page if item.path == ".claude/skills/pdf/SKILL.md")
    assert [v.tool for v in pdf.variants] == [Tool.CLAUDE_CODE, Tool.CURSOR, Tool.OPENCODE]
    assert pdf.model_families == [ModelFamily.CLAUDE, ModelFamily.CURSOR, ModelFamily.OPENCODE]
    assert world.repositories.documents["acme/tools"].skills_count == 2


@respx.mock
async def test_deleting_the_primary_copy_promotes_another(world: World) -> None:
    mock_search(("acme/tools", False))
    files = {".claude/skills/pdf/SKILL.md": SKILL, ".cursor/skills/pdf/SKILL.md": SKILL}
    mock_repository("acme/tools", "sha1", files)
    await world.indexer(queries=["filename:SKILL.md"]).run()

    mock_repository("acme/tools", "sha2", {".cursor/skills/pdf/SKILL.md": SKILL})
    await world.indexer(queries=["filename:SKILL.md"]).run()

    [remaining] = world.items[ItemKind.SKILL].documents.values()
    assert remaining.is_primary
    assert [v.path for v in remaining.variants] == [".cursor/skills/pdf/SKILL.md"]


@respx.mock
async def test_scan_stores_each_file_last_commit_date(world: World) -> None:
    mock_search(("acme/tools", False))
    route = mock_repository(
        "acme/tools",
        "sha1",
        {"skills/pdf/SKILL.md": SKILL},
        dates={"skills/pdf/SKILL.md": "2026-03-04T05:06:07Z"},
    )

    await world.indexer().run()

    [skill] = world.items[ItemKind.SKILL].documents.values()
    expected = datetime(2026, 3, 4, 5, 6, 7, tzinfo=UTC)
    assert skill.last_commit_at == expected
    assert skill.last_activity_at == expected
    assert skill.blob_sha == blob_sha(SKILL)
    assert route.calls.last.request.url.params["sha"] == "sha1"
    assert route.calls.last.request.url.params["per_page"] == "1"


@respx.mock
async def test_rescan_fetches_dates_only_for_new_or_changed_files(world: World) -> None:
    mock_search(("acme/tools", False))
    csv = SKILL.replace("Use pypdf.", "Use csv.")
    mock_repository(
        "acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL, "skills/csv/SKILL.md": csv}
    )
    await world.indexer().run()

    route = mock_repository(
        "acme/tools",
        "sha2",
        {
            "skills/pdf/SKILL.md": SKILL,  # unchanged: its date is reused
            "skills/csv/SKILL.md": csv + " Now with headers.",  # changed
            "skills/new/SKILL.md": SKILL.replace("name: pdf", "name: new"),  # new
        },
    )
    route.reset()
    await world.indexer().run()

    fetched = sorted(call.request.url.params["path"] for call in route.calls)
    assert fetched == ["skills/csv/SKILL.md", "skills/new/SKILL.md"]
    assert all(d.last_commit_at for d in world.items[ItemKind.SKILL].documents.values())


@respx.mock
async def test_grouped_item_is_as_recent_as_its_newest_copy(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository(
        "acme/tools",
        "sha1",
        {".claude/skills/pdf/SKILL.md": SKILL, ".cursor/skills/pdf/SKILL.md": SKILL},
        dates={
            ".claude/skills/pdf/SKILL.md": "2025-01-01T00:00:00Z",
            ".cursor/skills/pdf/SKILL.md": "2026-10-01T00:00:00Z",
        },
    )

    await world.indexer(queries=["filename:SKILL.md"]).run()

    [item], _ = await world.items[ItemKind.SKILL].find(
        ItemFilter(), sort=ItemSort.NAME, skip=0, limit=10
    )
    assert item.last_activity_at == datetime(2026, 10, 1, tzinfo=UTC)
    assert [v.last_commit_at for v in item.variants] == [
        datetime(2025, 1, 1, tzinfo=UTC),
        datetime(2026, 10, 1, tzinfo=UTC),
    ]


@respx.mock
async def test_unchanged_repository_backfills_missing_dates(world: World) -> None:
    mock_search(("acme/tools", False))
    route = mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    await world.indexer().run()
    skills = world.items[ItemKind.SKILL]
    # An item indexed before last activity was stored.
    [(item_id, skill)] = skills.documents.items()
    skills.documents[item_id] = skill.model_copy(
        update={"last_commit_at": None, "last_activity_at": None, "blob_sha": None}
    )
    tree_route = respx.get(f"{BASE}/repos/acme/tools/git/trees/sha1")
    trees_before, commits_before = tree_route.call_count, route.call_count

    await world.indexer().run()

    assert tree_route.call_count == trees_before  # not re-indexed
    assert route.call_count == commits_before + 1
    backfilled = skills.documents[item_id]
    assert backfilled.last_commit_at == datetime(2026, 11, 1, 10, tzinfo=UTC)
    assert backfilled.last_activity_at == backfilled.last_commit_at

    await world.indexer().run()
    assert route.call_count == commits_before + 1  # nothing left to backfill


@respx.mock
async def test_repository_cut_short_keeps_its_page_and_is_indexed_again(world: World) -> None:
    mock_search(("acme/tools", False))
    files = {"skills/pdf/SKILL.md": SKILL, "skills/zip/SKILL.md": SKILL.replace("pdf", "zip")}
    mock_repository("acme/tools", "sha1", files)
    # The second file fails, after the first one was stored.
    broken = respx.get(f"{BASE}/repos/acme/tools/contents/skills/zip/SKILL.md").mock(
        return_value=httpx.Response(500)
    )

    await world.indexer().run()

    assert len(world.items[ItemKind.SKILL].documents) == 1
    repository = await world.repositories.get("acme/tools")
    assert repository is not None
    assert repository.commit_sha == ""

    broken.mock(return_value=httpx.Response(200, text=files["skills/zip/SKILL.md"]))
    status = await world.indexer().run()

    assert status is IndexJobStatus.SUCCEEDED
    assert len(world.items[ItemKind.SKILL].documents) == 2
    repository = await world.repositories.get("acme/tools")
    assert repository is not None
    assert (repository.commit_sha, repository.skills_count) == ("sha1", 2)


@respx.mock
async def test_time_budget_stops_a_large_repository_between_files(world: World) -> None:
    mock_search(("acme/tools", False))
    files = {f"skills/s{n}/SKILL.md": SKILL.replace("pdf", f"s{n}") for n in range(5)}
    mock_repository("acme/tools", "sha1", files)
    ticks = iter(range(100))

    def clock() -> datetime:
        # Every reading of the clock moves time forward by one minute.
        return NOW + timedelta(minutes=next(ticks))

    status = await world.indexer(clock=clock, time_budget_seconds=9 * 60).run()

    assert status is IndexJobStatus.PARTIAL
    assert world.jobs.jobs["1"].error == "time budget exhausted"
    assert 0 < len(world.items[ItemKind.SKILL].documents) < len(files)
    repository = await world.repositories.get("acme/tools")
    assert repository is not None
    assert repository.commit_sha == ""


@respx.mock
async def test_items_without_their_repository_are_indexed_again(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    await world.indexer().run()
    # An older scan stored the items but never saved the repository.
    del world.repositories.documents["acme/tools"]
    mock_search()

    status = await world.indexer().run()

    assert status is IndexJobStatus.SUCCEEDED
    repository = await world.repositories.get("acme/tools")
    assert repository is not None
    assert repository.skills_count == 1


WORKFLOW = (
    "---\non:\n  issues:\n    types: [opened]\nengine: claude\n---\n# Issue Triage\nLabel it."
)


@respx.mock
async def test_scan_indexes_agentic_workflows(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository(
        "acme/tools",
        "sha1",
        {
            ".github/workflows/issue-triage.md": WORKFLOW,
            ".github/workflows/issue-triage.lock.yml": "jobs: {}",
            ".github/workflows/ci.yml": "on: push",
            ".github/workflows/shared/tools.md": "---\ntools:\n  github:\n---\n",
        },
    )

    await world.indexer(
        queries=["path:.claude/agents", "path:.github/workflows extension:md"]
    ).run()

    [workflow] = world.items[ItemKind.WORKFLOW].documents.values()
    assert workflow.name == "Issue Triage"
    assert workflow.tool == Tool.GITHUB_AGENTIC_WORKFLOWS
    assert workflow.model_family == ModelFamily.CLAUDE
    assert workflow.model_families == [ModelFamily.CLAUDE]
    assert workflow.workflow is not None and workflow.workflow.triggers == ["issues"]
    assert workflow.last_commit_at is not None
    repo = world.repositories.documents["acme/tools"]
    assert (repo.skills_count, repo.agents_count, repo.workflows_count) == (0, 0, 1)


@respx.mock
async def test_repository_with_only_workflows_is_kept_when_pruning(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository(
        "acme/tools",
        "sha1",
        {".github/workflows/issue-triage.md": WORKFLOW, "skills/pdf/SKILL.md": SKILL},
    )
    queries = ["filename:SKILL.md", "path:.github/workflows extension:md"]
    await world.indexer(queries=queries).run()

    # Dropping the skills query prunes the skill but keeps the repository for its workflow.
    await world.indexer(queries=queries[1:]).run()

    assert len(world.items[ItemKind.SKILL].documents) == 0
    assert world.repositories.documents["acme/tools"].workflows_count == 1


@respx.mock
async def test_discovery_shares_the_repository_cap_between_queries(world: World) -> None:
    def search(request: httpx.Request) -> httpx.Response:
        prefix = "skill" if "SKILL" in request.url.params["q"] else "flow"
        names = [f"{prefix}/{n}" for n in range(10)]
        items = [{"path": "x.md", "repository": {"full_name": n, "private": False}} for n in names]
        return httpx.Response(200, json={"total_count": len(items), "items": items})

    respx.get(f"{BASE}/search/code").mock(side_effect=search)

    found = await world.indexer(
        queries=["filename:SKILL.md", "path:.github/workflows extension:md"], max_repositories=6
    ).discover_repositories()

    assert found == [f"skill/{n}" for n in range(3)] + [f"flow/{n}" for n in range(3)]


def mock_search_by_query(results: dict[str, list[str]], total: int | None = None) -> respx.Route:
    """Search results per query (`q`), the same on every page."""

    def search(request: httpx.Request) -> httpx.Response:
        names = results[request.url.params["q"]]
        items = [{"path": "x.md", "repository": {"full_name": n, "private": False}} for n in names]
        count = total if total is not None else len(items)
        return httpx.Response(200, json={"total_count": count, "items": items})

    return respx.get(f"{BASE}/search/code").mock(side_effect=search)


@respx.mock
async def test_discovery_reads_full_pages_up_to_the_page_cap(world: World) -> None:
    route = mock_search_by_query({"q": ["a/one"]}, total=10_000)

    await world.indexer(queries=["q"], search_max_pages=2).discover_repositories()

    pages = [
        (call.request.url.params["page"], call.request.url.params["per_page"])
        for call in route.calls
    ]
    assert pages == [("1", "50"), ("2", "50")]


@respx.mock
async def test_discovery_stops_on_the_page_holding_the_last_result(world: World) -> None:
    route = mock_search_by_query({"q": ["a/one"]}, total=100)

    await world.indexer(queries=["q"], search_max_pages=10).discover_repositories()

    assert route.call_count == 2


@respx.mock
async def test_discovery_stops_searching_once_the_cap_is_reached(world: World) -> None:
    route = mock_search_by_query({"q1": ["a/one", "a/two"], "q2": ["b/one"]}, total=10_000)

    found = await world.indexer(queries=["q1", "q2"], max_repositories=1).discover_repositories()

    assert found == ["a/one"]
    assert [call.request.url.params["q"] for call in route.calls] == ["q1"]


@respx.mock
async def test_discovery_gives_each_query_its_share_of_what_is_left(world: World) -> None:
    mock_search_by_query({"q1": ["a/1", "a/2", "a/3"], "q2": ["b/1", "b/2"]})

    two = await world.indexer(queries=["q1", "q2"], max_repositories=2).discover_repositories()
    three = await world.indexer(queries=["q1", "q2"], max_repositories=3).discover_repositories()

    assert two == ["a/1", "b/1"]
    assert three == ["a/1", "b/1", "b/2"]


@respx.mock
async def test_scan_adds_up_the_stats_of_every_repository(world: World) -> None:
    mock_search(
        ("acme/one", False), ("acme/two", False), ("acme/bad", False), ("acme/worse", False)
    )
    mock_repository("acme/one", "sha1", {"skills/a/SKILL.md": SKILL, "skills/b/SKILL.md": SKILL})
    mock_repository("acme/two", "sha2", {"skills/c/SKILL.md": SKILL, "skills/d/SKILL.md": SKILL})
    respx.get(f"{BASE}/repos/acme/bad").mock(return_value=httpx.Response(500))
    respx.get(f"{BASE}/repos/acme/worse").mock(return_value=httpx.Response(500))
    await world.indexer().run()
    mock_repository("acme/one", "sha3", {"skills/a/SKILL.md": SKILL})
    mock_repository("acme/two", "sha4", {"skills/c/SKILL.md": SKILL})

    await world.indexer().run()
    await world.indexer().run()

    first, second, third = (world.jobs.jobs[str(n)].stats for n in (1, 2, 3))
    assert (first.repositories_found, first.repositories_indexed) == (4, 2)
    assert (first.items_upserted, first.repositories_failed) == (4, 2)
    assert (second.items_upserted, second.items_removed) == (2, 2)
    assert third.repositories_unchanged == 2


@respx.mock
async def test_failed_scan_records_the_error(world: World) -> None:
    respx.get(f"{BASE}/search/code").mock(return_value=httpx.Response(422))

    await world.indexer().run()

    error = world.jobs.jobs["1"].error
    assert error is not None
    assert "422" in error


@respx.mock
async def test_files_at_the_size_limit_are_indexed(world: World) -> None:
    text = SKILL + "x" * (1_000 - len(SKILL))
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": text})

    await world.indexer().run()

    assert len(world.items[ItemKind.SKILL].documents) == 1


@respx.mock
async def test_repository_details_are_stored(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {".claude/agents/bug-hunter.md": AGENT})

    await world.indexer().run()

    repo = world.repositories.documents["acme/tools"]
    assert world.jobs.jobs["1"].error is None
    assert repo.description == "Demo"
    assert repo.language == "Python"
    assert (repo.skills_count, repo.agents_count, repo.workflows_count) == (0, 1, 0)


def test_indexer_clock_is_utc() -> None:
    assert indexer_module._utcnow().tzinfo is UTC


@respx.mock
async def test_force_reindexes_an_unchanged_repository(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    await world.indexer().run()

    await world.indexer().run(force=True)
    await world.indexer().run()

    forced, unchanged = world.jobs.jobs["2"].stats, world.jobs.jobs["3"].stats
    assert (forced.repositories_indexed, forced.repositories_unchanged) == (1, 0)
    assert (unchanged.repositories_indexed, unchanged.repositories_unchanged) == (0, 1)


@respx.mock
async def test_rate_limited_scan_records_why_it_stopped(world: World) -> None:
    respx.get(f"{BASE}/search/code").mock(
        return_value=httpx.Response(
            403, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "99999999999"}
        )
    )

    await world.indexer().run()

    error = world.jobs.jobs["1"].error
    assert error is not None
    assert "rate limit" in error


@respx.mock
async def test_scan_stops_when_the_budget_is_exactly_spent(world: World) -> None:
    mock_search(("acme/tools", False))
    repository_route = respx.get(f"{BASE}/repos/acme/tools")
    ticks = iter(range(100))

    def clock() -> datetime:
        # Every reading of the clock moves time forward by one minute.
        return NOW + timedelta(minutes=next(ticks))

    status = await world.indexer(clock=clock, time_budget_seconds=60).run()

    assert status is IndexJobStatus.PARTIAL
    assert not repository_route.called


@respx.mock
async def test_pruning_adds_up_what_every_kind_lost(world: World) -> None:
    mock_search(("acme/tools", False), ("acme/mixed", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    mock_repository(
        "acme/mixed",
        "sha2",
        {".claude/agents/bug-hunter.md": AGENT, "skills/csv/SKILL.md": SKILL},
    )
    await world.indexer().run()

    mock_search(("acme/tools", False))
    await world.indexer(queries=["path:nothing"]).run()

    # `acme/mixed` was not found again, and neither of its items matches the queries any more.
    assert world.jobs.jobs["2"].stats.items_removed == 3
    assert "acme/mixed" not in world.repositories.documents


@respx.mock
@pytest.mark.parametrize(
    ("kept_query", "counts"),
    [("filename:SKILL.md", (1, 0)), ("path:.claude/agents", (0, 1))],
)
async def test_pruning_recounts_what_each_repository_keeps(
    world: World, kept_query: str, counts: tuple[int, int]
) -> None:
    mock_search(("acme/mixed", False))
    mock_repository(
        "acme/mixed",
        "sha2",
        {".claude/agents/bug-hunter.md": AGENT, "skills/csv/SKILL.md": SKILL},
    )
    await world.indexer().run()
    mock_search()

    await world.indexer(queries=[kept_query]).run()

    mixed = world.repositories.documents["acme/mixed"]
    assert (mixed.skills_count, mixed.agents_count) == counts


@respx.mock
async def test_private_repository_is_not_indexed(world: World) -> None:
    respx.get(f"{BASE}/repos/acme/secret").mock(
        return_value=httpx.Response(
            200,
            json={
                "full_name": "acme/secret",
                "name": "secret",
                "owner": {"login": "acme"},
                "private": True,
                "html_url": "https://github.com/acme/secret",
                "default_branch": "main",
                "stargazers_count": 0,
            },
        )
    )

    result = await world.indexer().index_repository("acme/secret")

    assert result.unchanged is True
    assert world.repositories.documents == {}


@respx.mock
async def test_indexing_a_repository_twice_skips_the_unchanged_one_by_default(
    world: World,
) -> None:
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    indexer = world.indexer()

    first = await indexer.index_repository("acme/tools")
    second = await indexer.index_repository("acme/tools")
    forced = await indexer.index_repository("acme/tools", force=True)

    assert (first.unchanged, second.unchanged, forced.unchanged) == (False, True, False)


@respx.mock
async def test_files_are_read_at_the_indexed_commit(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    file_route = respx.get(f"{BASE}/repos/acme/tools/contents/skills/pdf/SKILL.md")

    await world.indexer().run()

    assert [call.request.url.params["ref"] for call in file_route.calls] == ["sha1"]


@respx.mock
async def test_files_that_are_not_definitions_do_not_end_the_scan(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository(
        "acme/tools",
        "sha1",
        {
            "README.md": "# Readme",
            ".claude/agents/empty.md": "Just text, no name and no description.",
            ".claude/agents/bug-hunter.md": AGENT,
        },
    )

    await world.indexer().run()

    assert [d.path for d in world.items[ItemKind.AGENT].documents.values()] == [
        ".claude/agents/bug-hunter.md"
    ]


@respx.mock
async def test_directories_named_like_definitions_are_not_fetched(world: World) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    respx.get(f"{BASE}/repos/acme/tools/git/trees/sha1").mock(
        return_value=httpx.Response(
            200,
            json={
                "sha": "sha1",
                "tree": [
                    {"path": "skills/dir/SKILL.md", "type": "tree"},
                    {"path": "skills/pdf/SKILL.md", "type": "blob", "sha": "b1", "size": 10},
                ],
            },
        )
    )

    status = await world.indexer().run()

    assert status is IndexJobStatus.SUCCEEDED
    assert len(world.items[ItemKind.SKILL].documents) == 1


@respx.mock
async def test_discovery_takes_exactly_the_share_of_a_query(world: World) -> None:
    mock_search_by_query({"q1": ["a/1", "a/2", "a/3"], "q2": ["b/1", "b/2"]})

    found = await world.indexer(queries=["q1", "q2"], max_repositories=2).discover_repositories()

    assert found == ["a/1", "b/1"]


@respx.mock
async def test_backfill_counts_each_item_it_dates(world: World) -> None:
    mock_search(("acme/tools", False))
    route = mock_repository(
        "acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL, "skills/csv/SKILL.md": SKILL + " "}
    )
    await world.indexer().run()
    skills = world.items[ItemKind.SKILL]
    for item_id, skill in list(skills.documents.items()):
        skills.documents[item_id] = skill.model_copy(
            update={"last_commit_at": None, "last_activity_at": None}
        )

    filled = await world.indexer().backfill_activity("acme/tools", "sha1")

    assert filled == 2
    assert {call.request.url.params["path"] for call in route.calls} == {
        "skills/pdf/SKILL.md",
        "skills/csv/SKILL.md",
    }
    assert {call.request.url.params["sha"] for call in route.calls} == {"sha1"}


def searched_pages(route: respx.Route) -> list[tuple[str, int]]:
    params = [call.request.url.params for call in route.calls]
    return [(p["q"], int(p["page"])) for p in params]


@respx.mock
async def test_each_scan_continues_after_the_pages_of_the_previous_one(world: World) -> None:
    route = mock_search_by_query({"q1": [], "q2": []}, total=10_000)
    route.mock(side_effect=lambda request: _one_result(request, total=10_000))
    mock_missing_repositories()

    for _ in range(2):
        await world.indexer(queries=["q1", "q2"], search_max_pages=2).run()

    assert searched_pages(route) == [
        *[("q1", 1), ("q1", 2), ("q2", 1), ("q2", 2)],
        *[("q1", 3), ("q1", 4), ("q2", 3), ("q2", 4)],
    ]


def _one_result(request: httpx.Request, *, total: int) -> httpx.Response:
    """One repository per query and page, e.g. `q1/p3`."""
    params = request.url.params
    name = f"{params['q']}/p{params['page']}"
    items = [{"path": "x.md", "repository": {"full_name": name, "private": False}}]
    return httpx.Response(200, json={"total_count": total, "items": items})


def mock_missing_repositories() -> respx.Route:
    return respx.get(url__startswith=f"{BASE}/repos/").mock(return_value=httpx.Response(404))


@respx.mock
@pytest.mark.parametrize(
    ("total", "last_page"),
    # GitHub serves 1,000 results at most: 20 pages of 50.
    [(10_000, 20), (150, 3)],
)
async def test_search_starts_over_after_the_last_page(total: int, last_page: int) -> None:
    world = World()
    route = respx.get(f"{BASE}/search/code").mock(
        side_effect=lambda request: _one_result(request, total=total)
    )
    offsets = {"q": (last_page - 1) * 50}
    indexer = world.indexer(queries=["q"], search_max_pages=2)

    await indexer.discover_repositories(offsets)

    assert searched_pages(route) == [("q", last_page)]
    assert offsets == {"q": 0}


@respx.mock
async def test_position_past_the_last_page_starts_over(world: World) -> None:
    route = respx.get(f"{BASE}/search/code").mock(
        side_effect=lambda request: _one_result(request, total=10_000)
    )

    await world.indexer(queries=["q"], search_max_pages=1).discover_repositories({"q": 1000})

    assert searched_pages(route) == [("q", 1)]


@respx.mock
async def test_position_of_removed_queries_is_dropped(world: World) -> None:
    mock_search_by_query({"new": ["a/one"]}, total=10_000)
    offsets = {"old": 350}

    await world.indexer(queries=["new"], search_max_pages=2).discover_repositories(offsets)

    assert offsets == {"new": 100}


@respx.mock
@pytest.mark.parametrize(
    ("cap", "offset"),
    # Page 1 holds a/1 and a/2, page 2 holds b/1 and b/2.
    [(1, 1), (2, 2), (3, 3), (4, 4)],
)
async def test_results_past_the_repository_cap_are_left_to_the_next_scan(
    cap: int, offset: int
) -> None:
    def search(request: httpx.Request) -> httpx.Response:
        prefix = "a" if request.url.params["page"] == "1" else "b"
        names = [f"{prefix}/1", f"{prefix}/2"]
        items = [{"path": "x.md", "repository": {"full_name": n, "private": False}} for n in names]
        return httpx.Response(200, json={"total_count": 10_000, "items": items})

    respx.get(f"{BASE}/search/code").mock(side_effect=search)
    names = ["a/1", "a/2", "b/1", "b/2"]
    offsets: dict[str, int] = {}
    indexer = World().indexer(
        queries=["q"], search_max_pages=2, search_page_size=2, max_repositories=cap
    )

    assert await indexer.discover_repositories(offsets) == names[:cap]
    assert offsets == {"q": offset}
    if cap < 4:
        # The next scan starts with exactly the first result that did not fit.
        assert (await indexer.discover_repositories(offsets))[0] == names[cap]


@respx.mock
async def test_failed_search_keeps_the_position(world: World) -> None:
    route = respx.get(f"{BASE}/search/code").mock(
        side_effect=lambda request: _one_result(request, total=10_000)
    )
    mock_missing_repositories()
    indexer = world.indexer(queries=["q1", "q2"], search_max_pages=1)
    await indexer.run()
    # The second query fails after the first one was read.
    route.mock(
        side_effect=lambda request: (
            httpx.Response(422)
            if request.url.params["q"] == "q2"
            else _one_result(request, total=10_000)
        )
    )

    assert await indexer.run() is IndexJobStatus.FAILED

    progress = world.jobs.jobs["2"].progress
    assert [(entry.query, entry.offset) for entry in progress.positions] == [("q1", 50), ("q2", 50)]


@respx.mock
async def test_scan_cut_short_leaves_its_repositories_to_the_next_one(world: World) -> None:
    names = ["a/1", "a/2", "a/3"]
    route = mock_search_by_query({"filename:SKILL.md": names}, total=10_000)
    options: dict[str, Any] = {"queries": ["filename:SKILL.md"], "search_max_pages": 1}
    for name in names:
        mock_repository(name, "sha1", {"skills/pdf/SKILL.md": SKILL})
    limited = httpx.Response(
        403, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "99999999999"}
    )
    second = respx.get(f"{BASE}/repos/a/2")
    second.mock(return_value=limited)

    assert await world.indexer(**options).run() is IndexJobStatus.PARTIAL
    assert world.jobs.jobs["1"].progress.pending_repositories == ["a/2", "a/3"]
    mock_repository("a/2", "sha1", {"skills/pdf/SKILL.md": SKILL})
    route.mock(return_value=httpx.Response(200, json={"total_count": 10_000, "items": []}))
    assert await world.indexer(**options).run() is IndexJobStatus.SUCCEEDED

    job = world.jobs.jobs["2"]
    assert job.stats.repositories_indexed == 2
    assert job.progress.pending_repositories == []
    # The second scan had time left, so it also read the next page.
    assert searched_pages(route) == [("filename:SKILL.md", 1), ("filename:SKILL.md", 2)]


@respx.mock
@pytest.mark.parametrize(
    ("large", "left"),
    [(1, ["a/small"]), (2, ["a/big", "a/small"])],
    ids=["gives up a large repository", "retries one that came when the quota was nearly spent"],
)
async def test_first_repository_to_hit_the_rate_limit(
    world: World, monkeypatch: pytest.MonkeyPatch, large: int, left: list[str]
) -> None:
    monkeypatch.setattr(indexer_module, "LARGE_REPOSITORY_REQUESTS", large)
    mock_search_by_query({"filename:SKILL.md": ["a/big", "a/small"]})
    mock_repository("a/big", "sha1", {"skills/pdf/SKILL.md": SKILL})
    mock_repository("a/small", "sha1", {"skills/pdf/SKILL.md": SKILL})
    # Its second call is refused.
    respx.get(f"{BASE}/repos/a/big/branches/main").mock(
        return_value=httpx.Response(
            403, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "99999999999"}
        )
    )

    assert await world.indexer(queries=["filename:SKILL.md"]).run() is IndexJobStatus.PARTIAL

    assert world.jobs.jobs["1"].progress.pending_repositories == left


@respx.mock
async def test_scan_can_start_at_a_page_and_later_ones_continue_from_it(world: World) -> None:
    route = respx.get(f"{BASE}/search/code").mock(
        side_effect=lambda request: _one_result(request, total=10_000)
    )
    mock_missing_repositories()
    await world.indexer(queries=["q"], search_max_pages=1).run()

    await world.indexer(
        queries=["q"], search_start_page=4, search_max_pages=2, search_page_size=100
    ).run()
    await world.indexer(queries=["q"], search_max_pages=1).run()

    sizes = [int(call.request.url.params["per_page"]) for call in route.calls]
    assert list(zip(searched_pages(route), sizes, strict=True)) == [
        (("q", 1), 50),
        (("q", 4), 100),
        (("q", 5), 100),
        # 500 results were read: page 11 of 50 comes next.
        (("q", 11), 50),
    ]


@respx.mock
async def test_start_page_is_kept_when_the_scan_stops_before_searching(world: World) -> None:
    mock_search(("acme/tools", False))

    # No time at all: the scan ends before its first search.
    await world.indexer(queries=["q"], search_start_page=3, time_budget_seconds=0).run()

    assert [entry.offset for entry in world.jobs.jobs["1"].progress.positions] == [100]


@respx.mock
@pytest.mark.parametrize(("start_page", "offsets"), [(None, [50, 100, 50]), (4, [50, 200, 50])])
async def test_scan_of_some_queries_leaves_the_position_of_the_others(
    world: World, start_page: int | None, offsets: list[int]
) -> None:
    route = respx.get(f"{BASE}/search/code").mock(
        side_effect=lambda request: _one_result(request, total=10_000)
    )
    mock_missing_repositories()
    queries = ["q0", "q1", "q2"]
    await world.indexer(queries=queries, search_max_pages=1).run()

    await world.indexer(
        queries=queries, search_queries=["q1"], search_max_pages=1, search_start_page=start_page
    ).run()

    assert searched_pages(route)[len(queries) :] == [("q1", start_page or 2)]
    job = world.jobs.jobs["2"]
    assert job.queries == ["q1"]
    positions = {entry.query: entry.offset for entry in job.progress.positions}
    assert positions == dict(zip(queries, offsets, strict=True))


@respx.mock
async def test_scan_of_some_queries_keeps_the_items_of_the_others(world: World) -> None:
    queries = ["path:.claude/agents", "filename:SKILL.md"]
    mock_search(("acme/tools", False))
    files = {".claude/agents/bug.md": AGENT, "skills/pdf/SKILL.md": SKILL}
    mock_repository("acme/tools", "sha1", files)
    await world.indexer(queries=queries).run()

    status = await world.indexer(queries=queries, search_queries=["filename:SKILL.md"]).run()

    assert status is IndexJobStatus.SUCCEEDED
    job = world.jobs.jobs["2"]
    # Not seen as a change of queries, which would index the repository again.
    assert (job.stats.repositories_unchanged, job.stats.items_removed) == (1, 0)
    assert len(world.items[ItemKind.AGENT].documents) == 1
    assert len(world.items[ItemKind.SKILL].documents) == 1


def traces_of(world: World, job_id: str = "1") -> list[QueryTrace]:
    return world.jobs.jobs[job_id].query_traces


@respx.mock
async def test_each_query_has_its_own_trace(world: World) -> None:
    mock_search_by_query({"q1": ["a/1", "a/2"], "q2": ["a/2", "b/1"]}, total=120)
    mock_missing_repositories()
    ticks = iter(range(100))

    def clock() -> datetime:
        return NOW + timedelta(minutes=next(ticks))

    await world.indexer(
        clock=clock, queries=["q1", "q2"], search_max_pages=2, search_start_page=2
    ).run()

    first, second = traces_of(world)
    assert (first.query, second.query) == ("q1", "q2")
    assert first.status is second.status is QueryTraceStatus.SUCCEEDED
    # 120 results are three pages of 50: the scan starts at the second one.
    assert (first.first_page, first.pages_read, first.total_results) == (2, 2, 120)
    # A repository counts for the first query that found it.
    assert (first.repositories_found, second.repositories_found) == (2, 1)
    assert first.error is None
    assert first.started_at is not None and first.finished_at is not None
    assert second.started_at is not None
    assert first.started_at < first.finished_at < second.started_at


@respx.mock
@pytest.mark.parametrize(
    ("response", "status"),
    [
        (httpx.Response(422), QueryTraceStatus.FAILED),
        (
            httpx.Response(
                403, headers={"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": "99999999999"}
            ),
            QueryTraceStatus.PARTIAL,
        ),
    ],
)
async def test_trace_of_a_query_that_stops_the_scan(
    world: World, response: httpx.Response, status: QueryTraceStatus
) -> None:
    ok = httpx.Response(200, json={"total_count": 0, "items": []})
    respx.get(f"{BASE}/search/code").mock(side_effect=[ok, response])

    await world.indexer(queries=["q1", "q2", "q3"]).run()

    first, stopped, skipped = traces_of(world)
    error = world.jobs.jobs["1"].error
    assert error
    assert first.status is QueryTraceStatus.SUCCEEDED
    assert (stopped.status, stopped.error, stopped.finished_at) == (status, error, NOW)
    assert (skipped.status, skipped.error) == (QueryTraceStatus.SKIPPED, error)
    assert skipped.started_at is None


@respx.mock
async def test_queries_are_skipped_when_the_scan_has_enough_repositories(world: World) -> None:
    mock_search_by_query({"q1": ["a/1"], "q2": ["b/1"]})
    mock_missing_repositories()

    await world.indexer(queries=["q1", "q2"], max_repositories=1).run()

    skipped = traces_of(world)[1]
    assert (skipped.status, skipped.error) == (QueryTraceStatus.SKIPPED, "repository limit reached")


@respx.mock
async def test_queries_are_skipped_when_time_runs_out_before_them(world: World) -> None:
    await world.indexer(queries=["q1", "q2"], time_budget_seconds=0).run()

    assert [(t.status, t.error) for t in traces_of(world)] == [
        (QueryTraceStatus.SKIPPED, "time budget exhausted")
    ] * 2


@respx.mock
async def test_traces_are_saved_while_the_scan_runs(world: World) -> None:
    seen: list[list[str]] = []

    def search(_: httpx.Request) -> httpx.Response:
        seen.append([trace.status.value for trace in traces_of(world)])
        return httpx.Response(200, json={"total_count": 0, "items": []})

    respx.get(f"{BASE}/search/code").mock(side_effect=search)

    await world.indexer(queries=["q1", "q2"]).run()

    assert seen == [["running", "pending"], ["succeeded", "running"]]


@respx.mock
async def test_only_the_searched_queries_are_traced(world: World) -> None:
    mock_search_by_query({"q2": []})

    await world.indexer(queries=["q1", "q2"], search_queries=["q2"]).run()

    assert [trace.query for trace in traces_of(world)] == ["q2"]


@respx.mock
async def test_scan_records_its_search_parameters(world: World) -> None:
    mock_search_by_query({"q0": [], "q1": [], "q2": []})

    await world.indexer(queries=["q0", "q1", "q2"], search_max_pages=2).run()
    await world.indexer(
        queries=["q0", "q1", "q2"],
        search_queries=["q0", "q2"],
        search_start_page=3,
        search_max_pages=4,
        search_page_size=100,
    ).run()

    assert [job.search_params for job in world.jobs.jobs.values()] == [
        SearchParams(queries=None, start_page=None, pages=2, page_size=50),
        SearchParams(queries=["q0", "q2"], start_page=3, pages=4, page_size=100),
    ]


class RecordingJobs(FakeIndexJobRepository):
    """Keeps every state of the query traces a scan saved, as the admin page may read them."""

    def __init__(self) -> None:
        super().__init__()
        self.created: list[list[QueryTrace]] = []
        self.saved: list[list[QueryTraceStatus]] = []

    async def create(self, document: Any) -> str:
        self.created.append([trace.model_copy() for trace in document.query_traces])
        return await super().create(document)

    async def save_query_traces(self, job_id: str, traces: list[QueryTrace]) -> None:
        self.saved.append([trace.status for trace in traces])
        await super().save_query_traces(job_id, traces)


@respx.mock
async def test_query_traces_are_saved_as_the_scan_goes(world: World) -> None:
    world.jobs = RecordingJobs()
    mock_search_by_query({"q": ["a/1"]})
    mock_missing_repositories()

    await world.indexer(queries=["q"]).run()

    assert [trace.status for trace in world.jobs.created[0]] == [QueryTraceStatus.PENDING]
    assert world.jobs.saved[0] == [QueryTraceStatus.RUNNING]
    assert world.jobs.saved[-1] == [QueryTraceStatus.SUCCEEDED]


def _stop_scan_inside(world: World, full_name: str, offset: list[int]) -> None:
    """The scan runs out of time while it reads the first file of `full_name`."""
    files = {"skills/a/SKILL.md": SKILL, "skills/b/SKILL.md": SKILL.replace("pdf", "b")}
    mock_repository(full_name, "sha1", files)

    def spend_the_budget(_: httpx.Request) -> httpx.Response:
        offset[0] = 1000
        return httpx.Response(200, text=SKILL)

    respx.get(f"{BASE}/repos/{full_name}/contents/skills/a/SKILL.md").mock(
        side_effect=spend_the_budget
    )


@respx.mock
@pytest.mark.parametrize("earlier", ["indexed", "unchanged"])
async def test_repository_that_ran_out_of_time_is_retried_after_other_progress(
    world: World, earlier: str
) -> None:
    results = {"q": ["a/1"]}
    mock_search_by_query(results)
    mock_repository("a/1", "sha1", {"skills/pdf/SKILL.md": SKILL})
    if earlier == "unchanged":
        await world.indexer(queries=["q"]).run()
    results["q"] = ["a/1", "a/2"]
    offset = [0]
    _stop_scan_inside(world, "a/2", offset)

    def clock() -> datetime:
        return NOW + timedelta(seconds=offset[0])

    status = await world.indexer(clock=clock, queries=["q"], time_budget_seconds=100).run()

    assert status is IndexJobStatus.PARTIAL
    job = world.jobs.jobs["2" if earlier == "unchanged" else "1"]
    assert job.progress.pending_repositories == ["a/2"]


@respx.mock
async def test_a_truncated_tree_is_logged_and_still_indexed(
    world: World, caplog: pytest.LogCaptureFixture
) -> None:
    mock_search(("acme/tools", False))
    mock_repository("acme/tools", "sha1", {"skills/pdf/SKILL.md": SKILL})
    respx.get(f"{BASE}/repos/acme/tools/git/trees/sha1").mock(
        return_value=httpx.Response(
            200,
            json={
                "sha": "sha1",
                "truncated": True,
                "tree": [{"path": "skills/pdf/SKILL.md", "type": "blob", "sha": "b1", "size": 10}],
            },
        )
    )

    await world.indexer().run()

    assert "repository tree truncated" in caplog.messages
    assert len(world.items[ItemKind.SKILL].documents) == 1
