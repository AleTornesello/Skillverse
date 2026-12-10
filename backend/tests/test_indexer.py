from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
import respx

from app.integrations.github.client import GitHubClient
from app.models.catalog import ItemKind, ModelFamily, Tool
from app.models.index_job import IndexJobStatus
from app.repositories.items import ItemFilter, ItemSort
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


def mock_repository(full_name: str, sha: str, files: dict[str, str]) -> None:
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
                "topics": ["claude"],
            },
        )
    )
    respx.get(f"{BASE}/repos/{full_name}/branches/main").mock(
        return_value=httpx.Response(200, json={"name": "main", "commit": {"sha": sha}})
    )
    tree = [{"path": path, "type": "blob", "size": len(text)} for path, text in files.items()]
    tree.append({"path": ".claude/agents", "type": "tree"})
    respx.get(f"{BASE}/repos/{full_name}/git/trees/{sha}").mock(
        return_value=httpx.Response(200, json={"sha": sha, "tree": tree})
    )
    for path, text in files.items():
        respx.get(f"{BASE}/repos/{full_name}/contents/{path}").mock(
            return_value=httpx.Response(200, text=text)
        )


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

    assert route.call_count == 3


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

    status = await world.indexer(clock=clock, time_budget_seconds=90).run()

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
