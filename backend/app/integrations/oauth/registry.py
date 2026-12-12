"""The OAuth providers this deployment offers, built from the settings."""

from pydantic import SecretStr

from app.core.config import Settings
from app.integrations.oauth.base import OAuthProvider
from app.integrations.oauth.google import GoogleProvider


def _credentials(client_id: str | None, secret: SecretStr | None) -> tuple[str, str] | None:
    if not client_id or secret is None or not secret.get_secret_value():
        return None
    return client_id, secret.get_secret_value()


def build_oauth_providers(settings: Settings) -> dict[str, OAuthProvider]:
    """Configured providers by name, in the order the web app shows them.

    A provider needs its client id and secret; all of them need `AUTH_SECRET`, which signs the
    OAuth state cookie.
    """
    if settings.auth_secret is None or not settings.auth_secret.get_secret_value():
        return {}
    candidates: list[tuple[type[OAuthProvider], tuple[str, str] | None]] = [
        (GoogleProvider, _credentials(settings.google_client_id, settings.google_client_secret)),
        # New providers go here, e.g.:
        # (GitHubProvider, _credentials(settings.github_client_id, settings.github_client_secret)),
    ]
    return {
        provider.name: provider(*credentials)
        for provider, credentials in candidates
        if credentials is not None
    }
