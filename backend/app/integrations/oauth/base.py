"""Authorization code flow (with PKCE) shared by every OAuth provider."""

import base64
import hashlib
import logging
import secrets
from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Any, ClassVar
from urllib.parse import urlencode

import httpx

from app.core.errors import OAuthError

logger = logging.getLogger(__name__)

# Upper bound for every call to a provider: sign-in runs inside a user request.
HTTP_TIMEOUT_SECONDS = 10.0


@dataclass(frozen=True)
class OAuthProfile:
    """The account a provider vouched for, in a provider-neutral shape."""

    provider: str
    # The provider's stable account id. Identities are matched on this, never on the email.
    subject: str
    email: str | None = None
    display_name: str | None = None
    avatar_url: str | None = None
    # A suggestion for the Skillverse username of a new account (e.g. a GitHub login).
    username_hint: str | None = None


def new_code_verifier() -> str:
    """A PKCE code verifier (RFC 7636): 43 to 128 unreserved characters."""
    return secrets.token_urlsafe(48)


def code_challenge(verifier: str) -> str:
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    return base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")


class OAuthProvider(ABC):
    """One OAuth 2.0 provider. Subclasses set the class attributes and `fetch_profile`."""

    # Name used in URLs and stored on identities (`/auth/oauth/<name>/...`). Never change it.
    name: ClassVar[str]
    # Shown on the sign-in button ("Continue with <label>").
    label: ClassVar[str]
    authorize_endpoint: ClassVar[str]
    token_endpoint: ClassVar[str]
    scopes: ClassVar[tuple[str, ...]]
    # Providers that do not support PKCE (RFC 7636) set this to False.
    supports_pkce: ClassVar[bool] = True

    def __init__(self, client_id: str, client_secret: str) -> None:
        self.client_id = client_id
        self._client_secret = client_secret

    def extra_authorize_params(self) -> dict[str, str]:
        """Provider-specific query parameters for the authorization URL."""
        return {}

    def authorization_url(self, *, redirect_uri: str, state: str, code_verifier: str) -> str:
        params = {
            "response_type": "code",
            "client_id": self.client_id,
            "redirect_uri": redirect_uri,
            "scope": " ".join(self.scopes),
            "state": state,
            **self.extra_authorize_params(),
        }
        if self.supports_pkce:
            params["code_challenge"] = code_challenge(code_verifier)
            params["code_challenge_method"] = "S256"
        return f"{self.authorize_endpoint}?{urlencode(params)}"

    async def exchange_code(
        self, http: httpx.AsyncClient, *, code: str, redirect_uri: str, code_verifier: str
    ) -> str:
        """Trade the authorization code for an access token."""
        data = {
            "grant_type": "authorization_code",
            "code": code,
            "redirect_uri": redirect_uri,
            "client_id": self.client_id,
            "client_secret": self._client_secret,
        }
        if self.supports_pkce:
            data["code_verifier"] = code_verifier
        body = await self._request_json(
            http, "POST", self.token_endpoint, data=data, headers={"Accept": "application/json"}
        )
        token = body.get("access_token")
        if not isinstance(token, str) or not token:
            raise OAuthError(f"{self.label} did not return an access token")
        return token

    @abstractmethod
    async def fetch_profile(self, http: httpx.AsyncClient, access_token: str) -> OAuthProfile:
        """Read the signed-in account from the provider."""

    async def _request_json(
        self, http: httpx.AsyncClient, method: str, url: str, **kwargs: Any
    ) -> dict[str, Any]:
        try:
            response = await http.request(method, url, timeout=HTTP_TIMEOUT_SECONDS, **kwargs)
        except httpx.HTTPError as exc:
            raise OAuthError(f"Could not reach {self.label}") from exc
        if response.is_error:
            # The body may echo the code or token: log the status only.
            logger.warning(
                "oauth provider call failed",
                extra={"provider": self.name, "status": response.status_code, "url": url},
            )
            raise OAuthError(f"{self.label} refused the sign-in")
        try:
            body = response.json()
        except ValueError as exc:
            raise OAuthError(f"{self.label} sent an unreadable response") from exc
        if not isinstance(body, dict):
            raise OAuthError(f"{self.label} sent an unreadable response")
        return body
