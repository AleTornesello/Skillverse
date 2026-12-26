from urllib.parse import parse_qs, urlparse

import httpx
import pytest
import respx
from pydantic import SecretStr

from app.core.config import Settings
from app.core.errors import OAuthError
from app.integrations.oauth.base import code_challenge
from app.integrations.oauth.google import GoogleProvider
from app.integrations.oauth.registry import build_oauth_providers

TOKEN_URL = GoogleProvider.token_endpoint
USERINFO_URL = GoogleProvider.userinfo_endpoint
NO_TOKEN_MESSAGE = "Google did not return an access token"  # noqa: S105


@pytest.fixture
def google() -> GoogleProvider:
    return GoogleProvider("client-id", "client-secret")


def test_authorization_url_carries_state_and_pkce(google: GoogleProvider) -> None:
    url = google.authorization_url(
        redirect_uri="https://site.example/cb", state="st4te", code_verifier="v" * 50
    )

    parsed = urlparse(url)
    params = {k: v[0] for k, v in parse_qs(parsed.query).items()}
    assert f"{parsed.scheme}://{parsed.netloc}{parsed.path}" == GoogleProvider.authorize_endpoint
    assert params["client_id"] == "client-id"
    assert params["redirect_uri"] == "https://site.example/cb"
    assert params["state"] == "st4te"
    assert params["scope"] == "openid email profile"
    assert params["code_challenge"] == code_challenge("v" * 50)
    assert params["code_challenge_method"] == "S256"
    assert "client-secret" not in url


@respx.mock
async def test_exchange_and_profile(google: GoogleProvider) -> None:
    token_route = respx.post(TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "at-1", "token_type": "Bearer"})
    )
    respx.get(USERINFO_URL).mock(
        return_value=httpx.Response(
            200,
            json={
                "sub": "1234",
                "email": "ada.lovelace@example.com",
                "email_verified": True,
                "name": "Ada Lovelace",
                "picture": "https://lh3.example/ada.png",
            },
        )
    )

    async with httpx.AsyncClient() as http:
        token = await google.exchange_code(
            http, code="c0de", redirect_uri="https://site.example/cb", code_verifier="ver"
        )
        profile = await google.fetch_profile(http, token)

    sent = parse_qs(token_route.calls.last.request.content.decode())
    assert sent["code"] == ["c0de"]
    assert sent["code_verifier"] == ["ver"]
    assert sent["client_secret"] == ["client-secret"]
    assert profile.provider == "google"
    assert profile.subject == "1234"
    assert profile.email == "ada.lovelace@example.com"
    assert profile.display_name == "Ada Lovelace"
    assert profile.username_hint == "ada.lovelace"


@respx.mock
async def test_unverified_email_is_ignored(google: GoogleProvider) -> None:
    respx.get(USERINFO_URL).mock(
        return_value=httpx.Response(
            200, json={"sub": "1", "email": "x@example.com", "email_verified": False}
        )
    )

    async with httpx.AsyncClient() as http:
        profile = await google.fetch_profile(http, "token")

    assert profile.email is None


@respx.mock
async def test_refused_code_raises(google: GoogleProvider) -> None:
    respx.post(TOKEN_URL).mock(return_value=httpx.Response(400, json={"error": "invalid_grant"}))

    async with httpx.AsyncClient() as http:
        with pytest.raises(OAuthError):
            await google.exchange_code(http, code="bad", redirect_uri="r", code_verifier="v")


@respx.mock
async def test_profile_without_subject_raises(google: GoogleProvider) -> None:
    respx.get(USERINFO_URL).mock(return_value=httpx.Response(200, json={"email": "x@y.z"}))

    async with httpx.AsyncClient() as http:
        with pytest.raises(OAuthError):
            await google.fetch_profile(http, "token")


def test_registry_offers_only_configured_providers() -> None:
    base = Settings(auth_secret=SecretStr("s"), google_client_id=None, google_client_secret=None)
    configured = base.model_copy(
        update={"google_client_id": "id", "google_client_secret": SecretStr("secret")}
    )
    without_secret = configured.model_copy(update={"auth_secret": None})

    assert build_oauth_providers(base) == {}
    assert list(build_oauth_providers(configured)) == ["google"]
    assert build_oauth_providers(without_secret) == {}


async def _exchange(google: GoogleProvider) -> str:
    async with httpx.AsyncClient() as http:
        return await google.exchange_code(
            http, code="c0de", redirect_uri="https://site.example/cb", code_verifier="ver"
        )


@respx.mock
@pytest.mark.parametrize(
    ("response", "message"),
    [
        (
            httpx.Response(200, json={"token_type": "Bearer"}),
            "Google did not return an access token",
        ),
        (httpx.Response(200, json={"access_token": ""}), "Google did not return an access token"),
        (httpx.Response(400, json={"error": "invalid_grant"}), "Google refused the sign-in"),
        (httpx.Response(200, text="<html>"), "Google sent an unreadable response"),
        (httpx.Response(200, json=["not", "an", "object"]), "Google sent an unreadable response"),
        (httpx.ConnectError("down"), "Could not reach Google"),
    ],
    ids=["no token", "empty token", "refused", "not json", "not an object", "unreachable"],
)
async def test_a_failing_provider_ends_the_sign_in_with_a_clear_error(
    google: GoogleProvider, response: httpx.Response | Exception, message: str
) -> None:
    route = respx.post(TOKEN_URL)
    if isinstance(response, Exception):
        route.mock(side_effect=response)
    else:
        route.mock(return_value=response)

    with pytest.raises(OAuthError) as error:
        await _exchange(google)

    assert error.value.message == message
