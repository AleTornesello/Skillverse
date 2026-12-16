import os
import time
from collections import Counter
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_stats_service
from app.core.config import Settings
from app.main import create_app
from app.models.catalog import (
    UNCATEGORIZED,
    CatalogItemDocument,
    ItemKind,
    ItemVariant,
    ModelFamily,
    RepositoryDocument,
    Tool,
    WorkflowDetails,
)
from app.services.stats import (
    MAX_GROWTH_WEEKS,
    TOP_CATEGORIES,
    TOP_LANGUAGES,
    TOP_REPOSITORIES,
    StatsService,
    _ranked,
    growth,
    week_start,
)
from tests.fakes import FakeItemRepository, FakeSourceRepositoryRepository

NOW = datetime(2026, 12, 1, tzinfo=UTC)

Data = tuple[dict[ItemKind, FakeItemRepository], FakeSourceRepositoryRepository]


def item(
    name: str,
    *,
    category: str = "testing",
    repo: str = "acme/tools",
    families: tuple[ModelFamily, ...] = (ModelFamily.CLAUDE,),
    tools: tuple[Tool, ...] = (Tool.CLAUDE_CODE,),
    activity: datetime | None = None,
    primary: bool = True,
    workflow: WorkflowDetails | None = None,
    created: datetime = NOW,
) -> CatalogItemDocument:
    path = f"items/{name}.md"
    url = f"https://github.com/{repo}/blob/sha1/{path}"
    variants = [
        ItemVariant(path=path, html_url=url, tool=tool, model_family=families[0], model=None)
        for tool in tools
    ]
    return CatalogItemDocument(
        name=name,
        description=f"{name} description",
        category=category,
        tags=[],
        tool=tools[0],
        model_family=families[0],
        model=None,
        frontmatter={},
        body="",
        repo_full_name=repo,
        path=path,
        commit_sha="sha1",
        html_url=url,
        content_hash=name,
        is_primary=primary,
        variants=variants if primary else [],
        model_families=list(families),
        last_activity_at=activity,
        workflow=workflow,
        indexed_at=NOW,
        created_at=created,
        updated_at=NOW,
    )


def repository(
    full_name: str, *, stars: int, language: str | None, skills: int = 0, agents: int = 0
) -> RepositoryDocument:
    owner, name = full_name.split("/")
    return RepositoryDocument(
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
        skills_count=skills,
        agents_count=agents,
        workflows_count=0,
        indexed_at=NOW,
        created_at=NOW,
        updated_at=NOW,
    )


async def build_data(now: datetime) -> Data:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for doc in [
        item(
            "reviewer",
            category="code-quality",
            families=(ModelFamily.CLAUDE, ModelFamily.GPT),
            tools=(Tool.CLAUDE_CODE, Tool.CODEX),
            activity=now - timedelta(days=3),
        ),
        item("tester", activity=now - timedelta(days=40)),
        # A copy of `tester` in another folder: only its primary copy counts.
        item("tester-copy", primary=False, activity=now),
        item("mystery", category=UNCATEGORIZED, repo="solo/agent"),
    ]:
        await items[ItemKind.AGENT].upsert(doc)
    await items[ItemKind.SKILL].upsert(
        item("pdf", category="testing", tools=(Tool.CLAUDE_CODE, Tool.CLAUDE_CODE))
    )
    for name, engine in [("triage", None), ("docs", "claude"), ("ci", "Claude")]:
        await items[ItemKind.WORKFLOW].upsert(
            item(
                name,
                category="documentation" if name == "docs" else "testing",
                families=(ModelFamily.COPILOT,),
                tools=(Tool.GITHUB_AGENTIC_WORKFLOWS,),
                activity=now - timedelta(days=200),
                workflow=WorkflowDetails(engine=engine),
            )
        )
    repositories = FakeSourceRepositoryRepository()
    for source in [
        repository("acme/tools", stars=50, language="Python", skills=1, agents=2),
        repository("acme/web", stars=900, language="TypeScript"),
        repository("solo/agent", stars=7, language="Python", agents=1),
        repository("solo/notes", stars=0, language=None),
    ]:
        await repositories.upsert(source)
    return items, repositories


@pytest.fixture
async def data() -> Data:
    return await build_data(datetime.now(UTC))


@pytest.fixture
def api(settings: Settings, data: Data) -> Iterator[TestClient]:
    items, repositories = data
    app = create_app(settings)
    app.dependency_overrides[get_stats_service] = lambda: StatsService(
        items=items,  # type: ignore[arg-type]
        repositories=repositories,  # type: ignore[arg-type]
    )
    with TestClient(app) as test_client:
        yield test_client


def test_stats_totals(api: TestClient) -> None:
    response = api.get("/api/v1/stats")

    assert response.status_code == 200
    body = response.json()
    assert body["items_total"] == 7
    assert body["repositories_total"] == 4
    assert body["owners_total"] == 2
    assert body["stars_total"] == 957
    assert body["kinds"] == [
        {"kind": "skill", "count": 1, "categories": 1},
        {"kind": "agent", "count": 3, "categories": 2},
        {"kind": "workflow", "count": 3, "categories": 2},
    ]


def test_stats_are_cacheable(api: TestClient) -> None:
    response = api.get("/api/v1/stats")

    assert response.headers["Cache-Control"] == "public, max-age=300, s-maxage=900"


def test_stats_rank_categories_across_kinds_without_uncategorized(api: TestClient) -> None:
    categories = api.get("/api/v1/stats").json()["top_categories"]

    assert categories == [
        {"slug": "testing", "name": "Testing", "count": 4},
        {"slug": "code-quality", "name": "Code quality", "count": 1},
        {"slug": "documentation", "name": "Documentation", "count": 1},
    ]


def test_stats_count_models_tools_and_engines(api: TestClient) -> None:
    body = api.get("/api/v1/stats").json()

    assert body["model_families"] == [
        {"model_family": "claude", "count": 4},
        {"model_family": "copilot", "count": 3},
        {"model_family": "gpt", "count": 1},
    ]
    # The skill copied twice for Claude Code counts once.
    assert body["tools"] == [
        {"tool": "claude-code", "count": 4},
        {"tool": "github-agentic-workflows", "count": 3},
        {"tool": "codex", "count": 1},
    ]
    # No engine means Copilot; engine names are compared case-insensitively.
    assert body["workflow_engines"] == [
        {"name": "claude", "count": 2},
        {"name": "copilot", "count": 1},
    ]


def test_stats_list_languages_and_repositories(api: TestClient) -> None:
    body = api.get("/api/v1/stats").json()

    assert body["languages"] == [
        {"name": "Python", "count": 2},
        {"name": "TypeScript", "count": 1},
    ]
    starred = [repo["full_name"] for repo in body["most_starred_repositories"]]
    assert starred == ["acme/web", "acme/tools", "solo/agent", "solo/notes"]
    largest = body["largest_repositories"]
    assert [repo["full_name"] for repo in largest][:2] == ["acme/tools", "solo/agent"]
    assert largest[0] == {
        "full_name": "acme/tools",
        "stars": 50,
        "language": "Python",
        "skills_count": 1,
        "agents_count": 2,
        "workflows_count": 0,
    }


def test_stats_count_recent_activity(api: TestClient) -> None:
    activity = api.get("/api/v1/stats").json()["activity"]

    assert activity == {
        "last_7_days": 1,
        "last_30_days": 1,
        "last_90_days": 2,
        "last_365_days": 5,
    }


def test_stats_of_an_empty_catalog(settings: Settings) -> None:
    app = create_app(settings)
    app.dependency_overrides[get_stats_service] = lambda: StatsService(
        items={kind: FakeItemRepository(kind) for kind in ItemKind},  # type: ignore[misc]
        repositories=FakeSourceRepositoryRepository(),  # type: ignore[arg-type]
    )
    with TestClient(app) as client:
        body = client.get("/api/v1/stats").json()

    assert body["items_total"] == 0
    assert body["repositories_total"] == 0
    assert body["top_categories"] == []
    assert body["most_starred_repositories"] == []
    assert body["activity"]["last_365_days"] == 0


def test_stats_reject_other_methods(api: TestClient) -> None:
    response = api.post("/api/v1/stats")

    assert response.status_code == 405


async def test_service_keeps_the_top_categories_only() -> None:
    items, repositories = await build_data(NOW)
    for index in range(TOP_CATEGORIES + 2):
        await items[ItemKind.SKILL].upsert(item(f"skill-{index}", category=f"topic-{index:02d}"))
    service = StatsService(items=items, repositories=repositories)  # type: ignore[arg-type]

    stats = await service.get_stats(NOW)

    assert len(stats.top_categories) == TOP_CATEGORIES
    assert stats.top_categories[0].slug == "testing"
    assert stats.generated_at == NOW


def test_stats_include_growth_up_to_this_week(api: TestClient) -> None:
    points = api.get("/api/v1/stats").json()["growth"]

    # Everything in the fixture was first indexed on NOW, a Tuesday.
    assert points[0] == {
        "week_start": "2026-11-30T00:00:00Z",
        "skills": 1,
        "agents": 3,
        "workflows": 3,
        "repositories": 4,
    }
    assert points[-1]["week_start"] == week_start(datetime.now(UTC)).isoformat().replace(
        "+00:00", "Z"
    )
    assert all(point["agents"] == 3 for point in points)


def test_week_start_is_monday_midnight_utc() -> None:
    assert week_start(datetime(2026, 12, 6, 23, 59, tzinfo=UTC)) == datetime(
        2026, 11, 30, tzinfo=UTC
    )
    assert week_start(datetime(2026, 12, 7, tzinfo=UTC)) == datetime(2026, 12, 7, tzinfo=UTC)


def test_growth_is_cumulative_and_fills_empty_weeks() -> None:
    w0 = datetime(2026, 11, 2, tzinfo=UTC)
    week = timedelta(weeks=1)
    points = growth(
        {
            ItemKind.AGENT: {w0: 2, w0 + 2 * week: 3},
            ItemKind.SKILL: {w0 + week: 1},
            ItemKind.WORKFLOW: {},
            None: {w0: 1, w0 + 3 * week: 1},
        },
        now=w0 + 3 * week + timedelta(days=2),
    )

    assert [(p.week_start, p.agents, p.skills, p.workflows, p.repositories) for p in points] == [
        (w0, 2, 0, 0, 1),
        (w0 + week, 2, 1, 0, 1),
        (w0 + 2 * week, 5, 1, 0, 1),
        (w0 + 3 * week, 5, 1, 0, 2),
    ]


def test_growth_folds_very_old_weeks_into_the_first_one() -> None:
    now = datetime(2026, 12, 9, tzinfo=UTC)
    ancient = datetime(1990, 1, 1, tzinfo=UTC)
    points = growth({ItemKind.AGENT: {ancient: 4, week_start(now): 1}}, now)

    assert len(points) == MAX_GROWTH_WEEKS + 1
    assert points[0].agents == 4
    assert points[-1].agents == 5


def test_growth_of_an_empty_catalog() -> None:
    assert growth({ItemKind.AGENT: {}, None: {}}, NOW) == []


def test_ranking_breaks_ties_by_key() -> None:
    counts = Counter({"b": 2, "c": 5, "a": 2})

    assert _ranked(counts) == [("c", 5), ("a", 2), ("b", 2)]


def test_week_start_ignores_the_local_time_zone() -> None:
    previous = os.environ.get("TZ")
    os.environ["TZ"] = "Pacific/Auckland"
    time.tzset()
    try:
        # Sunday evening in UTC is already Monday in Auckland.
        start = week_start(datetime(2026, 12, 6, 20, tzinfo=UTC))
    finally:
        if previous is None:
            del os.environ["TZ"]
        else:
            os.environ["TZ"] = previous
        time.tzset()

    assert start == datetime(2026, 11, 30, tzinfo=UTC)


def test_growth_counts_nothing_for_kinds_without_data() -> None:
    week = week_start(NOW)

    [point] = growth({ItemKind.SKILL: {week: 2}}, NOW)

    assert (point.skills, point.agents, point.workflows, point.repositories) == (2, 0, 0, 0)


async def test_service_limits_languages_and_repositories_to_ten() -> None:
    items, repositories = await build_data(NOW)
    for index in range(12):
        await repositories.upsert(
            repository(f"acme/repo-{index:02d}", stars=index, language=f"lang-{index:02d}")
        )
    service = StatsService(items=items, repositories=repositories)  # type: ignore[arg-type]

    stats = await service.get_stats(NOW)

    assert len(stats.languages) == TOP_LANGUAGES
    assert len(stats.most_starred_repositories) == TOP_REPOSITORIES


async def test_service_reports_each_activity_window() -> None:
    items, repositories = await build_data(NOW)
    service = StatsService(items=items, repositories=repositories)  # type: ignore[arg-type]
    before = (await service.get_stats(NOW)).activity
    for position, days in enumerate([1, 10, 10, 60, 60, 60, 200, 200, 200, 200]):
        await items[ItemKind.SKILL].upsert(
            item(f"extra-{position}", activity=NOW - timedelta(days=days))
        )

    after = (await service.get_stats(NOW)).activity

    assert after.last_7_days - before.last_7_days == 1
    assert after.last_30_days - before.last_30_days == 3
    assert after.last_90_days - before.last_90_days == 6
    assert after.last_365_days - before.last_365_days == 10
