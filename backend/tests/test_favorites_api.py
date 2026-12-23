from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_catalog_service, get_current_user, get_favorite_service
from app.core.config import Settings
from app.core.errors import FavoritesLimitError, NotFoundError
from app.core.permissions import Permission, Role
from app.main import create_app
from app.models.auth import UserRead
from app.models.catalog import ItemKind
from app.services import favorites as favorites_module
from app.services.catalog import CatalogService
from app.services.favorites import FavoriteService
from tests.fakes import FakeFavoriteRepository, FakeItemRepository, FakeSourceRepositoryRepository
from tests.test_catalog_api import item

NOW = datetime(2026, 12, 1, tzinfo=UTC)
USER = UserRead(
    id="user-1",
    username="ada",
    display_name=None,
    avatar_url=None,
    has_password=True,
    providers=[],
    role=Role.USER,
    permissions=[Permission.FAVORITES_MANAGE],
    created_at=NOW,
)


@dataclass
class Clock:
    """Advances a minute on each call, so favorites saved in turn have distinct times."""

    moment: datetime = NOW
    step: timedelta = timedelta(minutes=1)

    def __call__(self) -> datetime:
        self.moment += self.step
        return self.moment


@dataclass
class World:
    items: dict[ItemKind, FakeItemRepository]
    favorites: FakeFavoriteRepository
    user: UserRead | None = field(default_factory=lambda: USER)

    def service(self, *, max_favorites: int = 1000) -> FavoriteService:
        return FavoriteService(
            self.favorites,  # type: ignore[arg-type]
            self.items,  # type: ignore[arg-type]
            max_favorites=max_favorites,
            now=Clock(),
        )

    def id_of(self, kind: ItemKind, name: str) -> str:
        return next(i for i, doc in self.items[kind].documents.items() if doc.name == name)


@pytest.fixture
async def world() -> World:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for doc in [
        item("alpha", category="qa"),
        item("beta", category="bug-hunting"),
        item("gamma", category="qa"),
    ]:
        await items[ItemKind.AGENT].upsert(doc)
    await items[ItemKind.SKILL].upsert(item("pdf", category="documents"))
    await items[ItemKind.WORKFLOW].upsert(item("triage", category="issue-triage"))
    return World(items=items, favorites=FakeFavoriteRepository())


@pytest.fixture
def api(settings: Settings, world: World) -> Iterator[TestClient]:
    app = create_app(settings)
    service = world.service()
    app.dependency_overrides[get_favorite_service] = lambda: service
    app.dependency_overrides[get_current_user] = lambda: world.user
    app.dependency_overrides[get_catalog_service] = lambda: CatalogService(
        items=world.items,  # type: ignore[arg-type]
        repositories=FakeSourceRepositoryRepository(),  # type: ignore[arg-type]
        favorites=world.favorites,  # type: ignore[arg-type]
    )
    with TestClient(app) as test_client:
        yield test_client


def _names(body: dict[str, list[dict[str, object]]]) -> list[object]:
    return [row["name"] for row in body["items"]]


# Endpoints


def test_add_list_and_remove_favorites(api: TestClient, world: World) -> None:
    pdf = world.id_of(ItemKind.SKILL, "pdf")
    beta = world.id_of(ItemKind.AGENT, "beta")

    assert api.put(f"/api/v1/favorites/skill/{pdf}").status_code == 204
    assert api.put(f"/api/v1/favorites/agent/{beta}").status_code == 204

    listed = api.get("/api/v1/favorites")
    assert listed.status_code == 200
    assert listed.headers["cache-control"] == "no-store"
    body = listed.json()
    assert body["total"] == 2
    # Newest first.
    assert [(row["kind"], row["item"]["name"]) for row in body["items"]] == [
        ("agent", "beta"),
        ("skill", "pdf"),
    ]
    assert body["items"][0]["item"]["kind"] == "agent"

    ids = api.get("/api/v1/favorites/ids")
    assert ids.status_code == 200
    assert ids.json() == {
        "items": [{"kind": "agent", "item_id": beta}, {"kind": "skill", "item_id": pdf}]
    }

    assert api.delete(f"/api/v1/favorites/agent/{beta}").status_code == 204
    assert api.get("/api/v1/favorites/ids").json() == {"items": [{"kind": "skill", "item_id": pdf}]}


@pytest.mark.parametrize("path", ["/favorites", "/favorites/ids", "/agents?favorites=true"])
def test_favorites_need_the_permission(api: TestClient, world: World, path: str) -> None:
    world.user = USER.model_copy(update={"permissions": []})

    response = api.get(f"/api/v1{path}")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_adding_twice_keeps_one_favorite(api: TestClient, world: World) -> None:
    pdf = world.id_of(ItemKind.SKILL, "pdf")

    api.put(f"/api/v1/favorites/skill/{pdf}")
    api.put(f"/api/v1/favorites/skill/{pdf}")

    assert api.get("/api/v1/favorites").json()["total"] == 1


def test_removing_a_missing_favorite_is_a_no_op(api: TestClient, world: World) -> None:
    pdf = world.id_of(ItemKind.SKILL, "pdf")

    assert api.delete(f"/api/v1/favorites/skill/{pdf}").status_code == 204


def test_list_favorites_of_one_kind_paginated(api: TestClient, world: World) -> None:
    for name in ["alpha", "beta", "gamma"]:
        api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, name)}")
    api.put(f"/api/v1/favorites/skill/{world.id_of(ItemKind.SKILL, 'pdf')}")

    body = api.get("/api/v1/favorites", params={"kind": "agent", "page": 2, "page_size": 2}).json()

    assert body["total"] == 3
    assert body["page"] == 2
    assert body["page_size"] == 2
    assert [row["item"]["name"] for row in body["items"]] == ["alpha"]


def test_list_leaves_out_favorites_whose_item_is_gone(api: TestClient, world: World) -> None:
    alpha = world.id_of(ItemKind.AGENT, "alpha")
    beta = world.id_of(ItemKind.AGENT, "beta")
    api.put(f"/api/v1/favorites/agent/{alpha}")
    api.put(f"/api/v1/favorites/agent/{beta}")
    del world.items[ItemKind.AGENT].documents[alpha]

    body = api.get("/api/v1/favorites").json()

    assert body["total"] == 1
    assert [row["item"]["name"] for row in body["items"]] == ["beta"]


def test_add_unknown_item_is_not_found(api: TestClient) -> None:
    response = api.put("/api/v1/favorites/skill/000000000000000000000099")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_add_item_of_another_kind_is_not_found(api: TestClient, world: World) -> None:
    # Ids are per kind: an agent's id does not name a workflow.
    gamma = world.id_of(ItemKind.AGENT, "gamma")

    assert api.put(f"/api/v1/favorites/workflow/{gamma}").status_code == 404


def test_unknown_kind_is_a_validation_error(api: TestClient) -> None:
    response = api.put("/api/v1/favorites/prompt/000000000000000000000001")

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_list_with_unknown_kind_is_a_validation_error(api: TestClient) -> None:
    response = api.get("/api/v1/favorites", params={"kind": "prompt"})

    assert response.status_code == 422


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/v1/favorites"),
        ("GET", "/api/v1/favorites/ids"),
        ("PUT", "/api/v1/favorites/skill/000000000000000000000001"),
        ("DELETE", "/api/v1/favorites/skill/000000000000000000000001"),
    ],
)
def test_favorites_require_sign_in(api: TestClient, world: World, method: str, path: str) -> None:
    world.user = None

    response = api.request(method, path)

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


# Favorites filter on the catalog lists


def test_item_list_filtered_to_favorites(api: TestClient, world: World) -> None:
    api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, 'gamma')}")
    api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, 'alpha')}")
    # A favorite of another kind does not leak into the agents list.
    api.put(f"/api/v1/favorites/skill/{world.id_of(ItemKind.SKILL, 'pdf')}")

    body = api.get("/api/v1/agents", params={"favorites": "true", "sort": "name"}).json()

    assert body["total"] == 2
    assert _names(body) == ["alpha", "gamma"]


def test_favorites_filter_combines_with_other_filters(api: TestClient, world: World) -> None:
    api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, 'alpha')}")
    api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, 'beta')}")

    body = api.get("/api/v1/agents", params={"favorites": "true", "category": "qa"}).json()

    assert _names(body) == ["alpha"]


def test_favorites_filter_without_favorites_is_empty(api: TestClient) -> None:
    body = api.get("/api/v1/workflows", params={"favorites": "true"}).json()

    assert body == {"items": [], "total": 0, "page": 1, "page_size": 20}


def test_favorites_filter_off_lists_everything(api: TestClient, world: World) -> None:
    api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, 'alpha')}")

    body = api.get("/api/v1/agents", params={"favorites": "false"}).json()

    assert body["total"] == 3


def test_category_counts_filtered_to_favorites(api: TestClient, world: World) -> None:
    api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, 'alpha')}")
    api.put(f"/api/v1/favorites/agent/{world.id_of(ItemKind.AGENT, 'gamma')}")

    body = api.get("/api/v1/categories", params={"kind": "agent", "favorites": "true"}).json()

    assert [(c["slug"], c["count"]) for c in body["items"]] == [("qa", 2)]


@pytest.mark.parametrize(
    "path", ["/api/v1/agents", "/api/v1/categories?kind=agent"], ids=["items", "categories"]
)
def test_favorites_filter_requires_sign_in(api: TestClient, world: World, path: str) -> None:
    world.user = None
    separator = "&" if "?" in path else "?"

    response = api.get(f"{path}{separator}favorites=true")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_anonymous_lists_work_without_the_filter(api: TestClient, world: World) -> None:
    world.user = None

    assert api.get("/api/v1/agents").json()["total"] == 3


# Service


async def test_service_refuses_favorites_past_the_limit(world: World) -> None:
    service = world.service(max_favorites=2)
    await service.add(USER.id, ItemKind.AGENT, world.id_of(ItemKind.AGENT, "alpha"))
    await service.add(USER.id, ItemKind.AGENT, world.id_of(ItemKind.AGENT, "beta"))

    with pytest.raises(FavoritesLimitError):
        await service.add(USER.id, ItemKind.AGENT, world.id_of(ItemKind.AGENT, "gamma"))
    # Saving one already saved is still fine at the limit.
    await service.add(USER.id, ItemKind.AGENT, world.id_of(ItemKind.AGENT, "beta"))
    assert await world.favorites.count(USER.id) == 2


async def test_service_keeps_users_apart(world: World) -> None:
    service = world.service()
    await service.add(USER.id, ItemKind.AGENT, world.id_of(ItemKind.AGENT, "alpha"))
    await service.add("user-2", ItemKind.AGENT, world.id_of(ItemKind.AGENT, "beta"))

    page = await service.list_favorites("user-2", None, page=1, page_size=20)

    assert [row.item.name for row in page.items] == ["beta"]


async def test_service_add_unknown_item_raises_not_found(world: World) -> None:
    with pytest.raises(NotFoundError):
        await world.service().add(USER.id, ItemKind.SKILL, "not-an-id")


def test_limit_error_maps_to_conflict(settings: Settings, world: World) -> None:
    app = create_app(settings)
    service = world.service(max_favorites=0)
    app.dependency_overrides[get_favorite_service] = lambda: service
    app.dependency_overrides[get_current_user] = lambda: world.user
    with TestClient(app) as client:
        response = client.put(f"/api/v1/favorites/skill/{world.id_of(ItemKind.SKILL, 'pdf')}")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "favorites_limit_reached"


async def test_the_same_id_in_another_kind_is_a_different_favorite() -> None:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for kind in (ItemKind.SKILL, ItemKind.AGENT):
        await items[kind].upsert(item("pdf"))
    favorites = FakeFavoriteRepository()
    service = FavoriteService(favorites, items)  # type: ignore[arg-type]
    item_id = next(iter(items[ItemKind.SKILL].documents))

    await service.add("user-1", ItemKind.SKILL, item_id)
    await service.add("user-1", ItemKind.AGENT, item_id)

    assert [(f.kind, f.item_id) for f in favorites.favorites] == [
        (ItemKind.SKILL, item_id),
        (ItemKind.AGENT, item_id),
    ]


def test_favorites_clock_is_utc() -> None:
    assert favorites_module._utcnow().tzinfo is UTC
