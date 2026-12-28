"""Accounts and sessions: sign-up, password and OAuth sign-in, and the current user."""

import asyncio
import logging
import re
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

import httpx

from app.core.errors import (
    ConflictError,
    InvalidCredentialsError,
    NotFoundError,
    OAuthError,
    UsernameTakenError,
)
from app.core.passwords import DUMMY_PASSWORD_HASH, hash_password, verify_password
from app.core.permissions import permissions_of
from app.core.tokens import hash_token, new_session_token, sign, unsign
from app.integrations.oauth.base import OAuthProfile, OAuthProvider, new_code_verifier
from app.models.auth import (
    AuthProviderRead,
    LoginRequest,
    OAuthIdentity,
    SessionDocument,
    UserCreate,
    UserDocument,
    UserRead,
)
from app.repositories.favorites import FavoriteRepository
from app.repositories.reports import ReportRepository
from app.repositories.sessions import SessionRepository
from app.repositories.users import StoredUser, UserRepository

logger = logging.getLogger(__name__)

# How long the browser may take between leaving for the provider and coming back.
OAUTH_STATE_TTL_SECONDS = 600
# Attempts at a free username for a new OAuth account before giving up.
_USERNAME_ATTEMPTS = 8


def _utcnow() -> datetime:
    return datetime.now(UTC)


def to_user_read(user: StoredUser) -> UserRead:
    return UserRead(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        avatar_url=user.avatar_url,
        has_password=user.password_hash is not None,
        providers=sorted({identity.provider for identity in user.identities}),
        role=user.role,
        permissions=sorted(permissions_of(user.role)),
        created_at=user.created_at,
    )


def safe_next_path(value: str | None) -> str:
    """A same-site path to return to after sign-in; anything else becomes `/`.

    Rejects absolute and protocol-relative URLs (`//evil.example`, `/\\evil.example`), so the
    sign-in cannot be used as an open redirect.
    """
    if not value or not value.startswith("/") or value.startswith(("//", "/\\")):
        return "/"
    if any(ch in value for ch in "\r\n\t") or len(value) > 512:
        return "/"
    return value


def username_candidates(hint: str | None) -> list[str]:
    """Usernames to try for a new OAuth account: the cleaned-up hint, then with suffixes."""
    base = re.sub(r"[^a-z0-9_-]+", "", (hint or "").lower())[:24] or "user"
    if len(base) < 3:
        base = f"{base}user"
    return [base] + [f"{base}-{secrets.randbelow(10_000):04d}" for _ in range(_USERNAME_ATTEMPTS)]


@dataclass(frozen=True)
class SignedIn:
    """A new session: the user and the token for the session cookie."""

    user: UserRead
    token: str


@dataclass(frozen=True)
class OAuthStart:
    """Where to send the browser, and the signed state to keep in a cookie until it returns."""

    authorization_url: str
    state_cookie: str


class AuthService:
    def __init__(
        self,
        users: UserRepository,
        sessions: SessionRepository,
        *,
        session_ttl: timedelta,
        providers: dict[str, OAuthProvider] | None = None,
        state_secret: str | None = None,
        http_factory: Callable[[], httpx.AsyncClient] = httpx.AsyncClient,
        now: Callable[[], datetime] = _utcnow,
        favorites: FavoriteRepository | None = None,
        reports: ReportRepository | None = None,
    ) -> None:
        self._users = users
        self._favorites = favorites
        self._reports = reports
        self._sessions = sessions
        self._session_ttl = session_ttl
        self._providers = providers or {}
        self._state_secret = state_secret
        self._http_factory = http_factory
        self._now = now

    # Sessions

    async def _start_session(self, user: StoredUser) -> SignedIn:
        token = new_session_token()
        now = self._now()
        await self._sessions.create(
            SessionDocument(
                token_hash=hash_token(token),
                user_id=user.id,
                created_at=now,
                expires_at=now + self._session_ttl,
            )
        )
        return SignedIn(user=to_user_read(user), token=token)

    async def current_user(self, token: str | None) -> UserRead | None:
        """The user signed in with this session token, or None (no, unknown or expired token)."""
        if not token:
            return None
        session = await self._sessions.find_active(hash_token(token), now=self._now())
        if session is None:
            return None
        user = await self._users.get(session.user_id)
        return None if user is None else to_user_read(user)

    async def sign_out(self, token: str | None) -> None:
        if token:
            await self._sessions.delete(hash_token(token))

    async def delete_account(self, user_id: str) -> None:
        """Erase the account, its favorites and reports, and end all of its sessions (GDPR right
        to erasure)."""
        await self._sessions.delete_for_user(user_id)
        if self._favorites is not None:
            await self._favorites.delete_for_user(user_id)
        if self._reports is not None:
            await self._reports.delete_for_user(user_id)
        await self._users.delete(user_id)
        logger.info("account deleted")

    # Username and password

    async def register(self, data: UserCreate) -> SignedIn:
        if await self._users.find_by_username(data.username) is not None:
            raise UsernameTakenError("This username is already taken")
        now = self._now()
        password_hash = await asyncio.to_thread(hash_password, data.password)
        user = await self._users.create(
            UserDocument(
                username=data.username,
                username_key=data.username.lower(),
                password_hash=password_hash,
                last_login_at=now,
                created_at=now,
                updated_at=now,
            )
        )
        logger.info("account created", extra={"method": "password"})
        return await self._start_session(user)

    async def sign_in(self, data: LoginRequest) -> SignedIn:
        user = await self._users.find_by_username(data.username.strip())
        # Hash even when there is no such user or password, so timing does not reveal which.
        encoded = user.password_hash if user and user.password_hash else DUMMY_PASSWORD_HASH
        valid = await asyncio.to_thread(verify_password, data.password, encoded)
        if user is None or user.password_hash is None or not valid:
            raise InvalidCredentialsError("Wrong username or password")
        user = await self._users.record_login(user.id, at=self._now()) or user
        return await self._start_session(user)

    # OAuth providers

    def providers(self) -> list[AuthProviderRead]:
        return [
            AuthProviderRead(
                name=provider.name,
                label=provider.label,
                authorize_url=f"/api/v1/auth/oauth/{provider.name}/authorize",
            )
            for provider in self._providers.values()
        ]

    def _provider(self, name: str) -> tuple[OAuthProvider, str]:
        provider = self._providers.get(name)
        if provider is None or not self._state_secret:
            raise NotFoundError(f"Sign-in with '{name}' is not available")
        return provider, self._state_secret

    def start_oauth(self, name: str, *, redirect_uri: str, next_path: str | None) -> OAuthStart:
        provider, secret = self._provider(name)
        state = secrets.token_urlsafe(24)
        verifier = new_code_verifier()
        cookie = sign(
            {
                "provider": provider.name,
                "state": state,
                "verifier": verifier,
                "next": safe_next_path(next_path),
                "exp": int(time.time()) + OAUTH_STATE_TTL_SECONDS,
            },
            secret,
        )
        url = provider.authorization_url(
            redirect_uri=redirect_uri, state=state, code_verifier=verifier
        )
        return OAuthStart(authorization_url=url, state_cookie=cookie)

    async def finish_oauth(
        self,
        name: str,
        *,
        code: str,
        state: str,
        state_cookie: str | None,
        redirect_uri: str,
    ) -> tuple[SignedIn, str]:
        """Complete the sign-in; returns the session and the path to send the browser to."""
        provider, secret = self._provider(name)
        saved = unsign(state_cookie, secret) if state_cookie else None
        if (
            saved is None
            or saved.get("provider") != provider.name
            or not isinstance(saved.get("state"), str)
            or not secrets.compare_digest(saved["state"], state)
            or not isinstance(saved.get("exp"), int)
            or saved["exp"] < time.time()
            or not isinstance(saved.get("verifier"), str)
        ):
            raise OAuthError("The sign-in expired or did not start here; please try again")
        async with self._http_factory() as http:
            token = await provider.exchange_code(
                http, code=code, redirect_uri=redirect_uri, code_verifier=saved["verifier"]
            )
            profile = await provider.fetch_profile(http, token)
        user = await self._user_for_profile(profile)
        next_path = safe_next_path(
            saved.get("next") if isinstance(saved.get("next"), str) else None
        )
        return await self._start_session(user), next_path

    async def _user_for_profile(self, profile: OAuthProfile) -> StoredUser:
        now = self._now()
        user = await self._users.find_by_identity(profile.provider, profile.subject)
        if user is not None:
            refreshed = await self._users.record_login(
                user.id, at=now, display_name=profile.display_name, avatar_url=profile.avatar_url
            )
            return refreshed or user
        identity = OAuthIdentity(
            provider=profile.provider, subject=profile.subject, email=profile.email, linked_at=now
        )
        for username in username_candidates(profile.username_hint):
            try:
                user = await self._users.create(
                    UserDocument(
                        username=username,
                        username_key=username.lower(),
                        display_name=profile.display_name,
                        avatar_url=profile.avatar_url,
                        identities=[identity],
                        last_login_at=now,
                        created_at=now,
                        updated_at=now,
                    )
                )
            except UsernameTakenError:
                continue
            except ConflictError:
                # The same account signed in twice at once and the other request created it.
                existing = await self._users.find_by_identity(profile.provider, profile.subject)
                if existing is not None:
                    return existing
                raise
            logger.info("account created", extra={"method": profile.provider})
            return user
        raise OAuthError("Could not pick a username for the new account; please try again")
