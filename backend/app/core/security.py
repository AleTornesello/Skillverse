"""Shared-secret checks for internal endpoints (e.g. the scheduled scan)."""

import secrets

from pydantic import SecretStr

from app.core.errors import ScanNotConfiguredError, UnauthorizedError


def verify_cron_secret(authorization: str | None, cron_secret: SecretStr | None) -> None:
    """Accept only `Authorization: Bearer <CRON_SECRET>`, the header Vercel schedules send.

    Without a configured secret the endpoint stays closed, so it can never run unauthenticated.
    """
    if cron_secret is None or not cron_secret.get_secret_value():
        raise ScanNotConfiguredError("Scheduled scans are disabled: CRON_SECRET is not set")
    expected = f"Bearer {cron_secret.get_secret_value()}"
    if authorization is None or not secrets.compare_digest(
        authorization.encode(), expected.encode()
    ):
        raise UnauthorizedError("Missing or invalid credentials")
