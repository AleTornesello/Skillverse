"""Sign in with Google (OpenID Connect, authorization code flow)."""

from typing import ClassVar

import httpx

from app.core.errors import OAuthError
from app.integrations.oauth.base import OAuthProfile, OAuthProvider


def _text(value: object) -> str | None:
    return value if isinstance(value, str) and value else None


class GoogleProvider(OAuthProvider):
    name: ClassVar[str] = "google"
    label: ClassVar[str] = "Google"
    authorize_endpoint: ClassVar[str] = "https://accounts.google.com/o/oauth2/v2/auth"
    token_endpoint: ClassVar[str] = "https://oauth2.googleapis.com/token"  # noqa: S105
    userinfo_endpoint: ClassVar[str] = "https://openidconnect.googleapis.com/v1/userinfo"
    scopes: ClassVar[tuple[str, ...]] = ("openid", "email", "profile")

    def extra_authorize_params(self) -> dict[str, str]:
        # Let people with several Google accounts pick one.
        return {"prompt": "select_account"}

    async def fetch_profile(self, http: httpx.AsyncClient, access_token: str) -> OAuthProfile:
        # Read over TLS straight from Google with the fresh token, so the claims need no
        # separate ID token signature check.
        info = await self._request_json(
            http,
            "GET",
            self.userinfo_endpoint,
            headers={"Authorization": f"Bearer {access_token}"},
        )
        subject = _text(info.get("sub"))
        if subject is None:
            raise OAuthError("Google did not identify the account")
        email = _text(info.get("email")) if info.get("email_verified") is True else None
        return OAuthProfile(
            provider=self.name,
            subject=subject,
            email=email,
            display_name=_text(info.get("name")),
            avatar_url=_text(info.get("picture")),
            username_hint=email.split("@", 1)[0] if email else _text(info.get("given_name")),
        )
