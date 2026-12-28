from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.api.dependencies import get_current_user, get_scan_query_service
from app.core.config import Settings
from app.main import create_app
from app.models.auth import UserRead
from app.services.scan_queries import ScanQueryService
from tests.fakes import FakeScanQueryRepository
from tests.test_favorites_api import USER, Clock
from tests.test_reports_api import ADMIN

URL = "/api/v1/scan-queries"


@pytest.fixture
def queries() -> FakeScanQueryRepository:
    return FakeScanQueryRepository("path:.claude/agents", "filename:SKILL.md")


def _client(
    settings: Settings, queries: FakeScanQueryRepository, user: UserRead | None
) -> TestClient:
    app = create_app(settings)
    service = ScanQueryService(queries, now=Clock())  # type: ignore[arg-type]
    app.dependency_overrides[get_scan_query_service] = lambda: service
    app.dependency_overrides[get_current_user] = lambda: user
    return TestClient(app)


@pytest.fixture
def api(settings: Settings, queries: FakeScanQueryRepository) -> Iterator[TestClient]:
    with _client(settings, queries, ADMIN) as test_client:
        yield test_client


def test_list_queries(api: TestClient) -> None:
    response = api.get(f"{URL}?page=2&page_size=1")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    body = response.json()
    assert (body["total"], body["page"], body["page_size"]) == (2, 2, 1)
    [row] = body["items"]
    assert (row["id"], row["query"], row["enabled"]) == ("q1", "filename:SKILL.md", True)


def test_add_a_query(api: TestClient, queries: FakeScanQueryRepository) -> None:
    response = api.post(URL, json={"query": "  path:antigravity/agents extension:md "})

    assert response.status_code == 201
    assert response.json() == {
        "id": "q2",
        "query": "path:antigravity/agents extension:md",
        "enabled": True,
        "created_at": "2026-12-01T00:01:00Z",
        "updated_at": "2026-12-01T00:01:00Z",
    }
    assert len(queries.rows) == 3


@pytest.mark.parametrize("body", [{}, {"query": "  "}, {"query": "x" * 257}, {"query": None}])
def test_adding_a_query_validates_it(
    api: TestClient, queries: FakeScanQueryRepository, body: dict[str, object]
) -> None:
    response = api.post(URL, json=body)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"
    assert len(queries.rows) == 2


def test_disable_then_edit_a_query(api: TestClient) -> None:
    disabled = api.patch(f"{URL}/q0", json={"enabled": False})

    assert disabled.status_code == 200
    assert disabled.json()["enabled"] is False
    assert disabled.json()["query"] == "path:.claude/agents"
    assert disabled.json()["updated_at"] == "2026-12-01T00:01:00Z"

    edited = api.patch(f"{URL}/q0", json={"query": "path:.github/agents"}).json()
    assert (edited["query"], edited["enabled"]) == ("path:.github/agents", False)


def test_editing_a_query_validates_it(api: TestClient) -> None:
    response = api.patch(f"{URL}/q0", json={"query": ""})

    assert response.status_code == 422


def test_the_same_query_is_refused_twice(api: TestClient) -> None:
    added = api.post(URL, json={"query": "filename:SKILL.md"})
    edited = api.patch(f"{URL}/q0", json={"query": "filename:SKILL.md"})

    for response in (added, edited):
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "scan_query_exists"


def test_remove_a_query(api: TestClient, queries: FakeScanQueryRepository) -> None:
    assert api.delete(f"{URL}/q0").status_code == 204
    assert [row.id for row in queries.rows] == ["q1"]


def test_unknown_queries_are_not_found(api: TestClient) -> None:
    for response in (api.patch(f"{URL}/q9", json={"enabled": True}), api.delete(f"{URL}/q9")):
        assert response.status_code == 404
        assert response.json()["error"]["code"] == "not_found"


@pytest.mark.parametrize(("user", "status"), [(None, 401), (USER, 403)])
@pytest.mark.parametrize(
    ("method", "path"), [("GET", ""), ("POST", ""), ("PATCH", "/q0"), ("DELETE", "/q0")]
)
def test_only_admins_manage_queries(
    settings: Settings,
    queries: FakeScanQueryRepository,
    user: UserRead | None,
    status: int,
    method: str,
    path: str,
) -> None:
    before = list(queries.rows)
    with _client(settings, queries, user) as api:
        response = api.request(method, URL + path, json={"query": "x"})

    assert response.status_code == status
    assert queries.rows == before
