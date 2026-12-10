from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.api.web import create_web_router


def test_root_serves_index(web_client: TestClient) -> None:
    response = web_client.get("/")

    assert response.status_code == 200
    assert "<title>Skillverse</title>" in response.text


def test_static_asset_is_served(web_client: TestClient) -> None:
    response = web_client.get("/assets/app.js")

    assert response.status_code == 200
    assert "skillverse" in response.text


def test_client_side_route_falls_back_to_index(web_client: TestClient) -> None:
    response = web_client.get("/skills/some-skill")

    assert response.status_code == 200
    assert "<title>Skillverse</title>" in response.text


def test_api_routes_take_precedence(web_client: TestClient) -> None:
    assert web_client.get("/api/v1/health").json() == {"status": "ok"}


def test_unknown_api_route_is_not_served_as_web_app(web_client: TestClient) -> None:
    response = web_client.get("/api/v1/does-not-exist")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_path_traversal_is_blocked(web_client: TestClient) -> None:
    response = web_client.get("/..%2Fsecret.txt")

    assert "outside the dist dir" not in response.text


def test_web_app_not_served_when_unconfigured(client: TestClient) -> None:
    assert client.get("/").status_code == 404


def test_missing_build_fails_fast(tmp_path: Path) -> None:
    with pytest.raises(RuntimeError, match="Web app build not found"):
        create_web_router(tmp_path)
