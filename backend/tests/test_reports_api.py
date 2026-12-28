from collections.abc import Iterator
from dataclasses import dataclass, field
from datetime import timedelta
from typing import Any

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.dependencies import get_client_key, get_current_user, get_report_service
from app.core.client_ip import client_key
from app.core.config import Settings
from app.core.errors import RateLimitedError
from app.core.permissions import Permission, Role
from app.main import create_app
from app.models.auth import UserRead
from app.models.catalog import ItemKind
from app.models.reports import ReportCreate
from app.services.reports import ReportService
from tests.fakes import FakeItemRepository, FakeRateLimitRepository, FakeReportRepository
from tests.test_catalog_api import item
from tests.test_favorites_api import USER, Clock

ADMIN = USER.model_copy(
    update={"id": "admin-1", "role": Role.ADMIN, "permissions": list(Permission)}
)


@dataclass
class World:
    items: dict[ItemKind, FakeItemRepository]
    reports: FakeReportRepository = field(default_factory=FakeReportRepository)
    user: UserRead | None = field(default_factory=lambda: USER)

    def id_of(self, kind: ItemKind) -> str:
        return next(iter(self.items[kind].documents))


@pytest.fixture
async def world() -> World:
    items = {kind: FakeItemRepository(kind) for kind in ItemKind}
    for kind in ItemKind:
        await items[kind].upsert(item(f"my-{kind.value}"))
    return World(items=items)


@pytest.fixture
def api(settings: Settings, world: World) -> Iterator[TestClient]:
    app = create_app(settings)
    service = ReportService(
        world.reports,  # type: ignore[arg-type]
        world.items,  # type: ignore[arg-type]
        FakeRateLimitRepository(),  # type: ignore[arg-type]
        now=Clock(),
    )
    app.dependency_overrides[get_report_service] = lambda: service
    app.dependency_overrides[get_current_user] = lambda: world.user
    with TestClient(app) as test_client:
        yield test_client


def _body(world: World, item_kind: ItemKind = ItemKind.SKILL, **fields: Any) -> dict[str, Any]:
    return {
        "kind": item_kind.value,
        "item_id": world.id_of(item_kind),
        "reason": "broken",
        **fields,
    }


@pytest.mark.parametrize("kind", list(ItemKind))
def test_report_an_item(api: TestClient, world: World, kind: ItemKind) -> None:
    response = api.post(
        "/api/v1/reports", json=_body(world, kind, reason="malicious", message="  Reads ~/.ssh \n")
    )

    assert response.status_code == 201
    body = response.json()
    assert body["kind"] == kind.value
    assert body["item_id"] == world.id_of(kind)
    assert body["item_name"] == f"my-{kind.value}"
    assert body["reason"] == "malicious"
    assert body["message"] == "Reads ~/.ssh"
    # Who sent it is kept, but never shown.
    assert "user_id" not in body
    assert world.reports.documents[0].user_id == USER.id


@pytest.mark.parametrize("fields", [{}, {"message": ""}, {"message": "   "}])
def test_the_message_is_optional(api: TestClient, world: World, fields: dict[str, str]) -> None:
    response = api.post("/api/v1/reports", json=_body(world, **fields))

    assert response.status_code == 201
    assert response.json()["message"] is None


def test_the_message_holds_up_to_200_characters(api: TestClient, world: World) -> None:
    # Spaces around the text do not count.
    fits = api.post("/api/v1/reports", json=_body(world, message=f" {'é' * 200} "))
    too_long = api.post("/api/v1/reports", json=_body(world, message="é" * 201))

    assert fits.status_code == 201
    assert too_long.status_code == 422
    assert too_long.json()["error"]["code"] == "validation_error"


@pytest.mark.parametrize("fields", [{"reason": "boring"}, {"reason": None}, {"kind": "prompt"}])
def test_unknown_reason_or_kind_is_a_validation_error(
    api: TestClient, world: World, fields: dict[str, Any]
) -> None:
    response = api.post("/api/v1/reports", json=_body(world, **fields))

    assert response.status_code == 422
    assert world.reports.documents == []


def test_reporting_an_unknown_item_is_not_found(api: TestClient, world: World) -> None:
    response = api.post("/api/v1/reports", json=_body(world, item_id="000000000000000000000099"))

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_reporting_again_replaces_the_report(api: TestClient, world: World) -> None:
    first = api.post("/api/v1/reports", json=_body(world, message="Old")).json()

    again = api.post("/api/v1/reports", json=_body(world, reason="copyright")).json()

    assert len(world.reports.documents) == 1
    assert (again["id"], again["reason"], again["message"]) == (first["id"], "copyright", None)
    assert again["created_at"] == first["created_at"]
    assert again["updated_at"] > first["updated_at"]


def test_admins_list_reports_last_sent_first(api: TestClient, world: World) -> None:
    for kind in ItemKind:
        api.post("/api/v1/reports", json=_body(world, kind))
    api.post("/api/v1/reports", json=_body(world, ItemKind.SKILL))
    world.user = ADMIN

    response = api.get("/api/v1/reports", params={"page_size": 2})

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert (body["total"], body["page"], body["page_size"]) == (3, 1, 2)
    assert [row["kind"] for row in body["items"]] == ["skill", "workflow"]
    rest = api.get("/api/v1/reports", params={"page_size": 2, "page": 2}).json()
    assert [row["kind"] for row in rest["items"]] == ["agent"]


def test_list_rejects_an_oversized_page(api: TestClient, world: World) -> None:
    world.user = ADMIN

    assert api.get("/api/v1/reports", params={"page_size": 101}).status_code == 422


def test_anyone_can_report_without_an_account(api: TestClient, world: World) -> None:
    world.user = None

    first = api.post("/api/v1/reports", json=_body(world))
    second = api.post("/api/v1/reports", json=_body(world))

    assert (first.status_code, second.status_code) == (201, 201)
    # Nothing tells anonymous visitors apart, so neither report replaces the other.
    assert [r.user_id for r in world.reports.documents] == [None, None]


def test_each_visitor_gets_a_few_reports_an_hour(api: TestClient, world: World) -> None:
    world.user = None
    statuses = [api.post("/api/v1/reports", json=_body(world)).status_code for _ in range(11)]

    assert statuses == [201] * 10 + [429]
    # Another visitor is not affected.
    api.app.dependency_overrides[get_client_key] = lambda: "someone-else"  # type: ignore[attr-defined]
    assert api.post("/api/v1/reports", json=_body(world)).status_code == 201


async def test_the_limit_ends_with_the_hour(world: World) -> None:
    clock = Clock(step=timedelta(0))
    service = ReportService(
        world.reports,  # type: ignore[arg-type]
        world.items,  # type: ignore[arg-type]
        FakeRateLimitRepository(),  # type: ignore[arg-type]
        now=clock,
    )
    data = ReportCreate.model_validate(_body(world))
    for _ in range(10):
        await service.submit(data, user_id=None, client="a")
    with pytest.raises(RateLimitedError):
        await service.submit(data, user_id=None, client="a")

    clock.step = timedelta(hours=1)

    assert (await service.submit(data, user_id=None, client="a")).reason == "broken"


def test_rate_limited_error_body(api: TestClient, world: World) -> None:
    for _ in range(10):
        api.post("/api/v1/reports", json=_body(world))

    assert api.post("/api/v1/reports", json=_body(world)).json()["error"]["code"] == "rate_limited"


def test_reading_reports_requires_sign_in(api: TestClient, world: World) -> None:
    world.user = None

    response = api.get("/api/v1/reports")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_users_cannot_read_reports(api: TestClient) -> None:
    response = api.get("/api/v1/reports")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"


def test_reports_stay_unread_until_marked(api: TestClient, world: World) -> None:
    report = api.post("/api/v1/reports", json=_body(world)).json()
    world.user = ADMIN

    def read_at() -> Any:
        return api.get("/api/v1/reports").json()["items"][0]["read_at"]

    # Listing them does not mark them.
    assert (read_at(), read_at()) == (None, None)
    assert api.put(f"/api/v1/reports/{report['id']}/read").status_code == 204
    assert read_at() is not None
    assert api.delete(f"/api/v1/reports/{report['id']}/read").status_code == 204
    assert read_at() is None


def test_a_report_sent_again_is_unread(api: TestClient, world: World) -> None:
    report = api.post("/api/v1/reports", json=_body(world)).json()
    world.user = ADMIN
    api.put(f"/api/v1/reports/{report['id']}/read")
    world.user = USER

    assert api.post("/api/v1/reports", json=_body(world)).json()["read_at"] is None


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
def test_marking_an_unknown_report_is_not_found(api: TestClient, world: World, method: str) -> None:
    world.user = ADMIN

    response = api.request(method, "/api/v1/reports/nope/read")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize("method", ["PUT", "DELETE"])
@pytest.mark.parametrize(("user", "status"), [(None, 401), (USER, 403)])
def test_only_admins_mark_reports(
    api: TestClient, world: World, method: str, user: UserRead | None, status: int
) -> None:
    api.post("/api/v1/reports", json=_body(world))
    world.user = user

    assert api.request(method, "/api/v1/reports/r0/read").status_code == status
    assert world.reports.documents[0].read_at is None


# Telling visitors apart


def _client_key(settings: Settings, headers: dict[str, str]) -> str:
    scope = {
        "type": "http",
        "client": ("203.0.113.7", 1234),
        "headers": [(k.encode(), v.encode()) for k, v in headers.items()],
    }
    return get_client_key(Request(scope), settings)


def test_the_forwarded_address_is_trusted_only_on_vercel(settings: Settings) -> None:
    forwarded = {"x-vercel-forwarded-for": "198.51.100.9"}
    on_vercel = settings.model_copy(update={"vercel_project_production_url": "sv.example"})

    assert _client_key(settings, forwarded) == client_key("203.0.113.7", "")
    assert _client_key(on_vercel, forwarded) == client_key("198.51.100.9", "")
    assert _client_key(on_vercel, {}) == client_key("203.0.113.7", "")


def test_the_client_key_hides_the_address_and_depends_on_the_secret(settings: Settings) -> None:
    secret = settings.model_copy(update={"auth_secret": SecretStr("s3cret")})

    assert "203.0.113.7" not in _client_key(secret, {})
    assert _client_key(secret, {}) == client_key("203.0.113.7", "s3cret")
    assert _client_key(secret, {}) != _client_key(settings, {})


@pytest.mark.parametrize(
    ("one", "other", "same"),
    [
        ("203.0.113.7", "203.0.113.8", False),
        # One customer holds a whole /64 network.
        ("2001:db8:1:2::1", "2001:db8:1:2:ffff::9", True),
        ("2001:db8:1:2::1", "2001:db8:1:3::1", False),
        ("::ffff:203.0.113.7", "203.0.113.7", True),
        ("unknown", "unknown", True),
    ],
)
def test_which_addresses_are_one_visitor(one: str, other: str, same: bool) -> None:
    assert (client_key(one, "s") == client_key(other, "s")) is same
