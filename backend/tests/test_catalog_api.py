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
)
from app.services.catalog import CatalogService, category_display_name
from tests.fakes import FakeItemRepository, FakeSourceRepositoryRepository

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def item(
    name: str,
    *,
    category: str = "qa",
    repo: str = "acme/tools",
    family: ModelFamily = ModelFamily.CLAUDE,
    age_days: int = 0,
) -> CatalogItemDocument:
    path = f"items/{name}.md"
    indexed_at = NOW - timedelta(days=age_days)
    return CatalogItemDocument(
        name=name,
        description=f"{name} description",
        category=category,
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
        indexed_at=indexed_at,
        created_at=indexed_at,
        updated_at=indexed_at,
    )


@pytest.fixture
async def data() -> tuple[dict[ItemKind, FakeItemRepository], FakeSourceRepositoryRepository]:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for doc in [
        item("zeta-tester"),
        item("alpha-tester", age_days=3),
        item("bug-hunter", category="bug-hunting", family=ModelFamily.GPT),
        item("other-repo-qa", repo="other/repo"),
    ]:
        await items[ItemKind.AGENT].upsert(doc)
    await items[ItemKind.SKILL].upsert(item("pdf", category="documents"))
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
            {"slug": "bug-hunting", "name": "Bug hunting", "count": 1},
            {"slug": "qa", "name": "QA", "count": 3},
        ],
        "total": 2,
        "page": 1,
        "page_size": 20,
    }


def test_categories_filter_by_model_family(api: TestClient) -> None:
    response = api.get("/api/v1/categories", params={"kind": "agent", "model_family": "gpt"})

    assert [c["slug"] for c in response.json()["items"]] == ["bug-hunting"]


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
