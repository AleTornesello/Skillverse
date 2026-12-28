import logging
from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from typing import ClassVar
from urllib.parse import parse_qs, urlparse

import httpx
import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.api.dependencies import get_auth_service, get_oauth_providers, require_user
from app.core.config import Settings
from app.core.logging import JsonFormatter
from app.core.permissions import ROLE_PERMISSIONS, Permission, Role
from app.integrations.oauth.base import OAuthProfile, OAuthProvider
from app.main import create_app
from app.services.auth import AuthService
from tests.fakes import FakeSessionRepository, FakeUserRepository

PASSWORD = "a-long-password"  # noqa: S105


class FakeProvider(OAuthProvider):
    name: ClassVar[str] = "fake"
    label: ClassVar[str] = "Fake"
    authorize_endpoint: ClassVar[str] = "https://fake.example/authorize"
    token_endpoint: ClassVar[str] = "https://fake.example/token"  # noqa: S105
    scopes: ClassVar[tuple[str, ...]] = ("profile",)

    def __init__(self) -> None:
        super().__init__("fake-client", "fake-secret")
        self.codes: list[str] = []
        self.profile = OAuthProfile(
            provider="fake", subject="sub-1", display_name="Ada", username_hint="ada"
        )

    async def exchange_code(
        self, http: httpx.AsyncClient, *, code: str, redirect_uri: str, code_verifier: str
    ) -> str:
        self.codes.append(code)
        return "access-token"

    async def fetch_profile(self, http: httpx.AsyncClient, access_token: str) -> OAuthProfile:
        return self.profile


@pytest.fixture
def users() -> FakeUserRepository:
    return FakeUserRepository()


@pytest.fixture
def provider() -> FakeProvider:
    return FakeProvider()


def _app(settings: Settings, users: FakeUserRepository, provider: FakeProvider) -> FastAPI:
    configured = settings.model_copy(
        update={
            "auth_secret": SecretStr("test-secret"),
            # The test client talks plain HTTP: it would not send Secure cookies back.
            "auth_cookie_secure": False,
            "public_site_url": "https://site.example",
        }
    )
    app = create_app(configured)
    sessions = FakeSessionRepository()
    app.dependency_overrides[get_oauth_providers] = lambda: {provider.name: provider}
    app.dependency_overrides[get_auth_service] = lambda: AuthService(
        users,  # type: ignore[arg-type]
        sessions,  # type: ignore[arg-type]
        session_ttl=timedelta(days=30),
        providers={provider.name: provider},
        state_secret="test-secret",  # noqa: S106
    )

    @app.get("/api/v1/test/private", dependencies=[Depends(require_user)])
    async def private() -> dict[str, bool]:
        return {"ok": True}

    return app


@pytest.fixture
def api(
    settings: Settings, users: FakeUserRepository, provider: FakeProvider
) -> Iterator[TestClient]:
    with TestClient(_app(settings, users, provider), follow_redirects=False) as client:
        yield client


def register(api: TestClient, username: str = "ada", password: str = PASSWORD) -> httpx.Response:
    return api.post("/api/v1/auth/register", json={"username": username, "password": password})


def test_anonymous_visitors_are_not_signed_in(api: TestClient) -> None:
    response = api.get("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_guard_rejects_anonymous_and_admits_signed_in_users(api: TestClient) -> None:
    assert api.get("/api/v1/test/private").status_code == 401

    register(api)

    assert api.get("/api/v1/test/private").json() == {"ok": True}


def test_register_signs_in(api: TestClient) -> None:
    response = register(api, "Ada_L")

    assert response.status_code == 201
    body = response.json()
    assert body["username"] == "Ada_L"
    assert body["has_password"] is True
    assert body["providers"] == []
    assert body["role"] == "user"
    assert body["permissions"] == ["account:delete", "favorites:manage"]
    assert "password_hash" not in body
    assert PASSWORD not in response.text
    cookie = response.headers["set-cookie"]
    assert "skillverse_session=" in cookie
    assert "HttpOnly" in cookie
    assert "samesite=lax" in cookie.lower()
    assert api.get("/api/v1/auth/me").json()["username"] == "Ada_L"


def test_register_ignores_a_requested_role(api: TestClient) -> None:
    response = api.post(
        "/api/v1/auth/register", json={"username": "eve", "password": PASSWORD, "role": "admin"}
    )

    assert response.json()["role"] == "user"
    assert api.get("/api/v1/auth/me").json()["role"] == "user"


async def test_a_new_role_applies_to_the_current_session(
    api: TestClient, users: FakeUserRepository
) -> None:
    register(api)

    await users.set_role("ada", Role.ADMIN, at=datetime.now(UTC))

    me = api.get("/api/v1/auth/me").json()
    assert me["role"] == "admin"
    assert set(me["permissions"]) == set(Permission)


def test_guard_rejects_users_without_the_permission(
    api: TestClient, users: FakeUserRepository, monkeypatch: pytest.MonkeyPatch
) -> None:
    assert api.delete("/api/v1/auth/me").status_code == 401
    register(api)
    monkeypatch.setitem(ROLE_PERMISSIONS, Role.USER, frozenset())

    response = api.delete("/api/v1/auth/me")

    assert response.status_code == 403
    assert response.json()["error"]["code"] == "forbidden"
    assert len(users.users) == 1


def test_session_cookie_is_secure_by_default(
    settings: Settings, users: FakeUserRepository, provider: FakeProvider
) -> None:
    app = _app(settings, users, provider)
    app.state.settings = app.state.settings.model_copy(update={"auth_cookie_secure": True})
    with TestClient(app) as client:
        response = register(client)

    assert "Secure" in response.headers["set-cookie"]


def test_register_rejects_a_taken_username_whatever_the_case(api: TestClient) -> None:
    register(api, "ada")

    response = register(api, "ADA")

    assert response.status_code == 409
    assert response.json()["error"]["code"] == "username_taken"


@pytest.mark.parametrize(
    ("username", "password"),
    [("ab", PASSWORD), ("has space", PASSWORD), ("x" * 33, PASSWORD), ("ada", "short")],
)
def test_register_validates_input(api: TestClient, username: str, password: str) -> None:
    response = register(api, username, password)

    assert response.status_code == 422
    assert response.json()["error"]["code"] == "validation_error"


def test_login_with_the_right_password(api: TestClient) -> None:
    register(api)
    api.cookies.clear()

    response = api.post("/api/v1/auth/login", json={"username": "ADA", "password": PASSWORD})

    assert response.status_code == 200
    assert response.json()["username"] == "ada"
    assert api.get("/api/v1/auth/me").status_code == 200


@pytest.mark.parametrize(("username", "password"), [("ada", "wrong-password"), ("bob", PASSWORD)])
def test_login_refuses_wrong_credentials(api: TestClient, username: str, password: str) -> None:
    register(api)
    api.cookies.clear()

    response = api.post("/api/v1/auth/login", json={"username": username, "password": password})

    assert response.status_code == 401
    assert response.json()["error"] == {
        "code": "invalid_credentials",
        "message": "Wrong username or password",
    }
    assert "set-cookie" not in response.headers


def test_login_validates_input(api: TestClient) -> None:
    response = api.post("/api/v1/auth/login", json={"username": "ada"})

    assert response.status_code == 422


def test_logout_ends_the_session(api: TestClient) -> None:
    register(api)
    token = api.cookies.get("skillverse_session")

    response = api.post("/api/v1/auth/logout")

    assert response.status_code == 204
    assert api.get("/api/v1/auth/me").status_code == 401
    # The old token no longer works even if a copy was kept.
    api.cookies.set("skillverse_session", token or "")
    assert api.get("/api/v1/auth/me").status_code == 401


def test_logout_when_anonymous_is_harmless(api: TestClient) -> None:
    assert api.post("/api/v1/auth/logout").status_code == 204


def test_providers_lists_configured_providers(api: TestClient) -> None:
    response = api.get("/api/v1/auth/providers")

    assert response.json() == {
        "items": [
            {"name": "fake", "label": "Fake", "authorize_url": "/api/v1/auth/oauth/fake/authorize"}
        ]
    }


def test_unknown_provider_is_not_found(api: TestClient) -> None:
    response = api.get("/api/v1/auth/oauth/myspace/authorize")

    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def _start(api: TestClient, next_path: str = "/skills") -> dict[str, str]:
    response = api.get("/api/v1/auth/oauth/fake/authorize", params={"next": next_path})
    assert response.status_code == 303
    assert "skillverse_oauth=" in response.headers["set-cookie"]
    location = urlparse(response.headers["location"])
    assert location.netloc == "fake.example"
    return {k: v[0] for k, v in parse_qs(location.query).items()}


def test_oauth_sign_in_creates_an_account_and_returns(
    api: TestClient, provider: FakeProvider
) -> None:
    params = _start(api)
    assert params["redirect_uri"] == "https://site.example/api/v1/auth/oauth/fake/callback"

    response = api.get(
        "/api/v1/auth/oauth/fake/callback", params={"code": "c0de", "state": params["state"]}
    )

    assert response.status_code == 303
    assert response.headers["location"] == "/skills"
    assert provider.codes == ["c0de"]
    me = api.get("/api/v1/auth/me").json()
    assert me["username"] == "ada"
    assert me["display_name"] == "Ada"
    assert me["providers"] == ["fake"]
    assert me["has_password"] is False


def test_oauth_sign_in_reuses_the_linked_account(
    api: TestClient, users: FakeUserRepository
) -> None:
    for _ in range(2):
        params = _start(api)
        api.get("/api/v1/auth/oauth/fake/callback", params={"code": "c", "state": params["state"]})

    assert len(users.users) == 1


def test_oauth_username_avoids_existing_accounts(api: TestClient) -> None:
    register(api, "ada")
    api.cookies.clear()
    params = _start(api)

    api.get("/api/v1/auth/oauth/fake/callback", params={"code": "c", "state": params["state"]})

    username = api.get("/api/v1/auth/me").json()["username"]
    assert username.startswith("ada-")


def test_oauth_rejects_a_mismatched_state(api: TestClient, provider: FakeProvider) -> None:
    _start(api)

    response = api.get("/api/v1/auth/oauth/fake/callback", params={"code": "c", "state": "forged"})

    assert response.status_code == 303
    assert response.headers["location"] == "/login?error=oauth_failed"
    assert provider.codes == []
    assert api.get("/api/v1/auth/me").status_code == 401


def test_oauth_rejects_a_callback_without_the_state_cookie(
    api: TestClient, provider: FakeProvider
) -> None:
    params = _start(api)
    api.cookies.clear()

    response = api.get(
        "/api/v1/auth/oauth/fake/callback", params={"code": "c", "state": params["state"]}
    )

    assert response.headers["location"] == "/login?error=oauth_failed"
    assert provider.codes == []


def test_oauth_cancelled_at_the_provider(api: TestClient) -> None:
    _start(api)

    response = api.get("/api/v1/auth/oauth/fake/callback", params={"error": "access_denied"})

    assert response.headers["location"] == "/login?error=oauth_cancelled"


@pytest.mark.parametrize("next_path", ["https://evil.example", "//evil.example", "/\\evil"])
def test_oauth_never_redirects_off_site(api: TestClient, next_path: str) -> None:
    params = _start(api, next_path)

    response = api.get(
        "/api/v1/auth/oauth/fake/callback", params={"code": "c", "state": params["state"]}
    )

    assert response.headers["location"] == "/"


def test_delete_account_erases_the_user_and_every_session(
    settings: Settings, users: FakeUserRepository, provider: FakeProvider
) -> None:
    app = _app(settings, users, provider)
    with (
        TestClient(app) as first_device,
        TestClient(app) as second_device,
    ):
        register(first_device)
        second_device.post("/api/v1/auth/login", json={"username": "ada", "password": PASSWORD})
        assert second_device.get("/api/v1/auth/me").status_code == 200

        response = first_device.delete("/api/v1/auth/me")

        assert response.status_code == 204
        assert users.users == {}
        assert first_device.get("/api/v1/auth/me").status_code == 401
        assert second_device.get("/api/v1/auth/me").status_code == 401
        login = first_device.post(
            "/api/v1/auth/login", json={"username": "ada", "password": PASSWORD}
        )
        assert login.status_code == 401
        # The username is free again.
        assert register(first_device).status_code == 201


def test_delete_account_requires_sign_in(api: TestClient) -> None:
    response = api.delete("/api/v1/auth/me")

    assert response.status_code == 401
    assert response.json()["error"]["code"] == "unauthorized"


def test_logs_hold_nothing_that_identifies_the_user(
    api: TestClient, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG, logger="app")
    credentials = {"username": "grace", "password": PASSWORD}
    user_id = api.post("/api/v1/auth/register", json=credentials).json()["id"]
    api.post("/api/v1/auth/register", json=credentials)
    api.post("/api/v1/auth/login", json={**credentials, "password": "wrong-password"})
    api.get("/api/v1/auth/oauth/grace/callback?code=grace&state=grace")
    api.delete("/api/v1/auth/me")

    messages = [record.message for record in caplog.records]
    assert "account created" in messages
    assert "account deleted" in messages
    assert "oauth sign-in with an unknown provider" in messages
    logged = "\n".join(JsonFormatter().format(record) for record in caplog.records)
    for private in ["grace", PASSWORD, "wrong-password", f'"{user_id}"', "testclient"]:
        assert private not in logged


@pytest.mark.parametrize("params", [{}, {"code": "c"}, {"error": "server_error"}])
def test_oauth_callback_without_a_sign_in_fails(api: TestClient, params: dict[str, str]) -> None:
    _start(api)

    response = api.get("/api/v1/auth/oauth/fake/callback", params=params)

    assert response.headers["location"] == "/login?error=oauth_failed"
