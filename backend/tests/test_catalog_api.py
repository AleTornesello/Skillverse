from collections.abc import Iterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_catalog_service
from app.core.config import Settings
from app.main import create_app
from app.models.catalog import (
    CatalogItemDocument,
    ItemKind,
    ModelFamily,
    RepositoryDocument,
    Tool,
    WorkflowDetails,
)
from app.models.favorites import FavoriteDocument
from app.repositories.items import CategoryCount, ItemFilter, ItemSort
from app.services.catalog import CatalogService, _category_read, category_display_name
from tests.fakes import FakeFavoriteRepository, FakeItemRepository, FakeSourceRepositoryRepository

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def item(
    name: str,
    *,
    category: str = "qa",
    subcategory: str | None = None,
    repo: str = "acme/tools",
    family: ModelFamily = ModelFamily.CLAUDE,
    age_days: int = 0,
    activity_days: int | None = None,
    stars: int = 0,
) -> CatalogItemDocument:
    path = f"items/{name}.md"
    indexed_at = NOW - timedelta(days=age_days)
    return CatalogItemDocument(
        name=name,
        description=f"{name} description",
        category=category,
        subcategory=subcategory,
        tags=[],
        tool=Tool.CLAUDE_CODE,
        model_family=family,
        model=None,
        frontmatter={"name": name},
        body=f"# {name}",
        repo_full_name=repo,
        path=path,
        commit_sha="sha1",
        html_url=f"https://github.com/{repo}/blob/sha1/{path}",
        content_hash=name,
        model_families=[family],
        repo_stars=stars,
        last_activity_at=None if activity_days is None else NOW - timedelta(days=activity_days),
        indexed_at=indexed_at,
        created_at=indexed_at,
        updated_at=indexed_at,
    )


@pytest.fixture
async def data() -> tuple[dict[ItemKind, FakeItemRepository], FakeSourceRepositoryRepository]:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for doc in [
        item("zeta-tester", activity_days=10),
        item("alpha-tester", age_days=3, activity_days=400),
        item("bug-hunter", category="bug-hunting", family=ModelFamily.GPT, activity_days=20),
        item("other-repo-qa", repo="other/repo", stars=500),
    ]:
        await items[ItemKind.AGENT].upsert(doc)
    await items[ItemKind.SKILL].upsert(item("pdf", category="documents"))
    await items[ItemKind.WORKFLOW].upsert(
        item("issue-triage", category="issue-triage", family=ModelFamily.COPILOT).model_copy(
            update={
                "tool": Tool.GITHUB_AGENTIC_WORKFLOWS,
                "workflow": WorkflowDetails(
                    triggers=["issues"],
                    engine="copilot",
                    tools=["github"],
                    safe_outputs=["add-labels"],
                ),
            }
        )
    )
    repositories = FakeSourceRepositoryRepository()
    await repositories.upsert(
        RepositoryDocument(
            full_name="acme/tools",
            owner="acme",
            name="tools",
            description="Tools",
            html_url="https://github.com/acme/tools",
            default_branch="main",
            stars=3,
            language=None,
            topics=[],
            commit_sha="sha1",
            skills_count=1,
            agents_count=3,
            workflows_count=1,
            indexed_at=NOW,
            created_at=NOW,
            updated_at=NOW,
        )
    )
    return items, repositories


@pytest.fixture
def api(
    settings: Settings,
    data: tuple[dict[ItemKind, FakeItemRepository], FakeSourceRepositoryRepository],
) -> Iterator[TestClient]:
    items, repositories = data
    app = create_app(settings)
    app.dependency_overrides[get_catalog_service] = lambda: CatalogService(
        items=items,  # type: ignore[arg-type]
        repositories=repositories,  # type: ignore[arg-type]
    )
    with TestClient(app) as test_client:
        yield test_client


def names(response_json: dict[str, object]) -> list[str]:
    items = response_json["items"]
    assert isinstance(items, list)
    return [entry["name"] for entry in items]


def test_category_display_name() -> None:
    assert category_display_name("bug-hunting") == "Bug hunting"
    assert category_display_name("qa") == "QA"
    assert category_display_name("ui-design") == "UI design"


def test_list_agent_categories(api: TestClient) -> None:
    response = api.get("/api/v1/categories", params={"kind": "agent"})

    assert response.status_code == 200
    assert response.json() == {
        "items": [
            {"slug": "bug-hunting", "name": "Bug hunting", "count": 1, "subcategories": []},
            {"slug": "qa", "name": "QA", "count": 3, "subcategories": []},
        ],
        "total": 2,
        "page": 1,
        "page_size": 20,
    }


def test_categories_filter_by_model_family(api: TestClient) -> None:
    response = api.get("/api/v1/categories", params={"kind": "agent", "model_family": "gpt"})

    assert [c["slug"] for c in response.json()["items"]] == ["bug-hunting"]


def test_categories_count_only_matching_items(api: TestClient) -> None:
    response = api.get("/api/v1/categories", params={"kind": "agent", "q": "tester"})

    assert response.status_code == 200
    assert [(c["slug"], c["count"]) for c in response.json()["items"]] == [("qa", 2)]


@pytest.fixture
async def divided(
    data: tuple[dict[ItemKind, FakeItemRepository], FakeSourceRepositoryRepository],
) -> None:
    items = data[0][ItemKind.SKILL]
    for name, subcategory in [
        ("run-tests", "general"),
        ("write-tests", "general"),
        ("e2e", "end-to-end-browser"),
        ("flaky", "regression-coverage"),
        ("coverage", "regression-coverage"),
    ]:
        await items.upsert(item(name, category="testing", subcategory=subcategory))
    # The same slug in another category.
    await items.upsert(item("misc", category="design", subcategory="general"))


@pytest.mark.usefixtures("divided")
def test_categories_list_their_subcategories_largest_first_and_general_last(
    api: TestClient,
) -> None:
    response = api.get("/api/v1/categories", params={"kind": "skill"})

    testing = next(c for c in response.json()["items"] if c["slug"] == "testing")
    assert testing == {
        "slug": "testing",
        "name": "Testing",
        "count": 5,
        "subcategories": [
            {"slug": "regression-coverage", "name": "Regression & coverage", "count": 2},
            {"slug": "end-to-end-browser", "name": "End-to-end & browser", "count": 1},
            {"slug": "general", "name": "General", "count": 2},
        ],
    }


@pytest.mark.usefixtures("divided")
def test_list_skills_of_a_subcategory(api: TestClient) -> None:
    params = {"category": "testing", "subcategory": "general"}

    body = api.get("/api/v1/skills", params=params).json()

    assert names(body) == ["run-tests", "write-tests"]
    assert body["total"] == 2


def test_list_skills_of_an_unknown_subcategory_is_empty(api: TestClient) -> None:
    params = {"category": "testing", "subcategory": "nope"}

    response = api.get("/api/v1/skills", params=params)

    assert response.status_code == 200
    assert response.json()["items"] == []


def test_list_skills_rejects_an_oversized_subcategory(api: TestClient) -> None:
    response = api.get("/api/v1/skills", params={"subcategory": "x" * 101})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_categories_filter_by_repository_and_activity(api: TestClient) -> None:
    params = {"kind": "agent", "repository": "acme", "updated_after": "2026-10-01T00:00:00Z"}

    response = api.get("/api/v1/categories", params=params)

    assert [(c["slug"], c["count"]) for c in response.json()["items"]] == [
        ("bug-hunting", 1),
        ("qa", 1),
    ]


def test_categories_reject_invalid_repository(api: TestClient) -> None:
    response = api.get("/api/v1/categories", params={"kind": "agent", "repository": "a b"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_categories_require_kind(api: TestClient) -> None:
    response = api.get("/api/v1/categories")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_agents_by_category_sorted_by_name(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"category": "qa", "page_size": 2})

    body = response.json()
    assert response.status_code == 200
    assert names(body) == ["alpha-tester", "other-repo-qa"]
    assert (body["total"], body["page"], body["page_size"]) == (3, 1, 2)
    first = body["items"][0]
    assert first["kind"] == "agent"
    assert first["model_family"] == "claude"
    assert "body" not in first


def test_list_agents_second_page(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"category": "qa", "page": 2, "page_size": 2})

    assert names(response.json()) == ["zeta-tester"]


def test_list_agents_sorted_by_recent(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"category": "qa", "sort": "recent"})

    assert names(response.json())[-1] == "alpha-tester"


def test_list_agents_sorted_by_last_update(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"sort": "updated"})

    # Unknown dates (other-repo-qa) come last.
    assert names(response.json()) == ["zeta-tester", "bug-hunter", "alpha-tester", "other-repo-qa"]


def test_list_agents_filter_by_repository(api: TestClient) -> None:
    by_owner = api.get("/api/v1/agents", params={"repository": "OTHER"}).json()
    by_name = api.get("/api/v1/agents", params={"repository": "acme/tools", "category": "qa"})

    assert names(by_owner) == ["other-repo-qa"]
    assert names(by_name.json()) == ["alpha-tester", "zeta-tester"]


def test_list_agents_filter_by_last_update(api: TestClient) -> None:
    recent = api.get("/api/v1/agents", params={"updated_after": "2026-11-01T00:00:00Z"})
    outdated = api.get("/api/v1/agents", params={"updated_before": "2026-07-01T00:00:00Z"})

    assert names(recent.json()) == ["bug-hunter", "zeta-tester"]
    assert names(outdated.json()) == ["alpha-tester"]


def test_list_agents_sorted_by_popularity(api: TestClient) -> None:
    most = api.get("/api/v1/agents", params={"sort": "stars_desc"})
    least = api.get("/api/v1/agents", params={"sort": "stars_asc"})

    # By stars; on equal stars the most recently updated first, both ways.
    assert names(most.json()) == ["other-repo-qa", "zeta-tester", "bug-hunter", "alpha-tester"]
    assert names(least.json()) == ["zeta-tester", "bug-hunter", "alpha-tester", "other-repo-qa"]


def test_list_agents_rejects_unknown_sort(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"sort": "stars"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_agents_filter_by_min_stars(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"min_stars": 100})

    assert names(response.json()) == ["other-repo-qa"]


def test_categories_filter_by_min_stars(api: TestClient) -> None:
    response = api.get("/api/v1/categories", params={"kind": "agent", "min_stars": 100})

    assert [(c["slug"], c["count"]) for c in response.json()["items"]] == [("qa", 1)]


def test_list_agents_rejects_negative_min_stars(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"min_stars": -1})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_agents_rejects_invalid_date(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"updated_after": "yesterday"})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_agents_search_in_a_category(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"q": "zeta", "category": "qa"})

    assert names(response.json()) == ["zeta-tester"]


def test_list_agents_spread_across_repositories(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"per_repo": 1, "page_size": 2})

    body = response.json()
    assert response.status_code == 200
    # Plain name order would be alpha, bug, other, zeta: acme/tools would fill the page.
    assert names(body) == ["alpha-tester", "other-repo-qa"]
    assert body["total"] == 4


def test_list_agents_spread_keeps_paging_through_every_item(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"per_repo": 1, "page": 2, "page_size": 2})

    assert names(response.json()) == ["bug-hunter", "zeta-tester"]


def test_list_agents_rejects_invalid_per_repo(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"per_repo": 0})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_agents_rejects_oversized_page(api: TestClient) -> None:
    response = api.get("/api/v1/agents", params={"page_size": 101})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_agents_rejects_unknown_model_family(api: TestClient) -> None:
    assert api.get("/api/v1/agents", params={"model_family": "nope"}).status_code == 422


def test_list_skills(api: TestClient) -> None:
    assert names(api.get("/api/v1/skills").json()) == ["pdf"]


def test_get_item_returns_full_text(api: TestClient) -> None:
    item_id = api.get("/api/v1/skills").json()["items"][0]["id"]

    response = api.get(f"/api/v1/skills/{item_id}")

    assert response.status_code == 200
    body = response.json()
    assert body["body"] == "# pdf"
    assert body["frontmatter"] == {"name": "pdf"}
    assert body["kind"] == "skill"


def test_list_workflows_with_their_details(api: TestClient) -> None:
    response = api.get("/api/v1/workflows", params={"model_family": "copilot"})

    assert response.status_code == 200
    [workflow] = response.json()["items"]
    assert workflow["name"] == "issue-triage"
    assert workflow["kind"] == "workflow"
    assert workflow["tool"] == "github-agentic-workflows"
    assert workflow["workflow"]["triggers"] == ["issues"]
    assert workflow["workflow"]["engine"] == "copilot"


def test_list_workflows_rejects_oversized_page(api: TestClient) -> None:
    response = api.get("/api/v1/workflows", params={"page_size": 101})

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_get_workflow(api: TestClient) -> None:
    item_id = api.get("/api/v1/workflows").json()["items"][0]["id"]

    body = api.get(f"/api/v1/workflows/{item_id}").json()

    assert body["kind"] == "workflow"
    assert body["workflow"]["safe_outputs"] == ["add-labels"]


def test_get_workflow_not_found(api: TestClient) -> None:
    response = api.get(f"/api/v1/workflows/{999:024x}")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_skills_have_no_workflow_details(api: TestClient) -> None:
    assert api.get("/api/v1/skills").json()["items"][0]["workflow"] is None


def test_list_workflow_categories(api: TestClient) -> None:
    response = api.get("/api/v1/categories", params={"kind": "workflow"})

    assert response.status_code == 200
    assert [c["slug"] for c in response.json()["items"]] == ["issue-triage"]


def test_repository_workflows(api: TestClient) -> None:
    assert names(api.get("/api/v1/repositories/acme/tools/workflows").json()) == ["issue-triage"]
    assert api.get("/api/v1/repositories/acme/tools").json()["workflows_count"] == 1


def test_get_item_not_found(api: TestClient) -> None:
    response = api.get("/api/v1/agents/unknown")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_get_repository(api: TestClient) -> None:
    response = api.get("/api/v1/repositories/acme/tools")

    assert response.status_code == 200
    assert response.json()["agents_count"] == 3


def test_get_repository_not_found(api: TestClient) -> None:
    response = api.get("/api/v1/repositories/acme/missing")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_repository_agents_are_ordered_by_category(api: TestClient) -> None:
    response = api.get("/api/v1/repositories/acme/tools/agents")

    assert response.status_code == 200
    assert names(response.json()) == ["bug-hunter", "alpha-tester", "zeta-tester"]


def test_repository_items_of_unknown_repository(api: TestClient) -> None:
    assert api.get("/api/v1/repositories/acme/missing/skills").status_code == 404


def test_repository_items_validate_pagination(api: TestClient) -> None:
    assert api.get("/api/v1/repositories/acme/tools/skills?page=0").status_code == 422


def test_catalog_endpoints_are_in_openapi_schema(api: TestClient) -> None:
    paths = api.get("/api/v1/openapi.json").json()["paths"]

    for path in [
        "/api/v1/categories",
        "/api/v1/skills",
        "/api/v1/skills/{item_id}",
        "/api/v1/agents",
        "/api/v1/agents/{item_id}",
        "/api/v1/repositories/{owner}/{name}",
        "/api/v1/repositories/{owner}/{name}/skills",
        "/api/v1/repositories/{owner}/{name}/agents",
        "/api/v1/workflows",
        "/api/v1/workflows/{item_id}",
        "/api/v1/repositories/{owner}/{name}/workflows",
    ]:
        assert path in paths


async def test_items_list_their_variants_and_match_any_variant_family(
    settings: Settings,
) -> None:
    from app.models.catalog import ItemVariant

    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    variants = [
        ItemVariant(
            path=f"{folder}/skills/a11y/SKILL.md",
            html_url=f"https://github.com/acme/tools/blob/sha1/{folder}/skills/a11y/SKILL.md",
            tool=tool,
            model_family=family,
            model=None,
        )
        for folder, tool, family in [
            (".claude", Tool.CLAUDE_CODE, ModelFamily.CLAUDE),
            (".codex", Tool.CODEX, ModelFamily.GPT),
        ]
    ]
    await items[ItemKind.SKILL].upsert(
        item("a11y").model_copy(
            update={"variants": variants, "model_families": [ModelFamily.CLAUDE, ModelFamily.GPT]}
        )
    )
    await items[ItemKind.SKILL].upsert(item("hidden-copy").model_copy(update={"is_primary": False}))
    app = create_app(settings)
    app.dependency_overrides[get_catalog_service] = lambda: CatalogService(
        items=items,  # type: ignore[arg-type]
        repositories=FakeSourceRepositoryRepository(),  # type: ignore[arg-type]
    )
    with TestClient(app) as api:
        body = api.get("/api/v1/skills", params={"model_family": "gpt"}).json()

    assert body["total"] == 1
    [listed] = body["items"]
    assert listed["model_families"] == ["claude", "gpt"]
    assert [v["tool"] for v in listed["variants"]] == ["claude-code", "codex"]


async def test_favorites_scope_needs_a_favorite_repository() -> None:
    service = CatalogService(
        items={kind: FakeItemRepository(kind) for kind in ItemKind},  # type: ignore[arg-type]
        repositories=FakeSourceRepositoryRepository(),  # type: ignore[arg-type]
    )

    with pytest.raises(RuntimeError) as error:
        await service.list_items(
            ItemKind.SKILL, ItemFilter(), sort=ItemSort.NAME, page=1, page_size=10, favorites_of="u"
        )

    assert str(error.value) == "CatalogService needs a FavoriteRepository to filter favorites"


async def test_favorites_scope_applies_to_the_kind_being_listed() -> None:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for kind in (ItemKind.SKILL, ItemKind.AGENT):
        await items[kind].upsert(item("pdf"))
        await items[kind].upsert(item("csv", category="data"))
    favorites = FakeFavoriteRepository()
    skill_id = next(i for i, d in items[ItemKind.SKILL].documents.items() if d.name == "pdf")
    await favorites.add(
        FavoriteDocument(user_id="u", kind=ItemKind.SKILL, item_id=skill_id, created_at=NOW)
    )
    service = CatalogService(
        items=items,  # type: ignore[arg-type]
        repositories=FakeSourceRepositoryRepository(),  # type: ignore[arg-type]
        favorites=favorites,  # type: ignore[arg-type]
    )

    skills = await service.list_items(
        ItemKind.SKILL, ItemFilter(), sort=ItemSort.NAME, page=1, page_size=10, favorites_of="u"
    )
    agents = await service.list_items(
        ItemKind.AGENT, ItemFilter(), sort=ItemSort.NAME, page=1, page_size=10, favorites_of="u"
    )
    categories = await service.list_categories(
        ItemKind.SKILL, ItemFilter(), page=1, page_size=10, favorites_of="u"
    )

    assert [i.name for i in skills.items] == ["pdf"]
    assert agents.items == []
    assert [c.slug for c in categories.items] == ["qa"]


def test_subcategories_are_ranked_by_size_then_slug_with_general_last() -> None:
    category = CategoryCount(slug="qa", count=10, subcategories={"b": 2, "general": 5, "a": 2})

    ranked = _category_read(category)

    assert [sub.slug for sub in ranked.subcategories] == ["a", "b", "general"]


@pytest.mark.parametrize("slug", ["", "-", "--"])
def test_category_display_name_of_a_slug_without_words_is_the_slug(slug: str) -> None:
    assert category_display_name(slug) == slug
