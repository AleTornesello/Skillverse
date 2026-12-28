import time
from datetime import UTC, datetime, timedelta
from typing import Any, ClassVar
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.core.errors import (
    ConflictError,
    InvalidCredentialsError,
    OAuthError,
    UsernameTakenError,
)
from app.core.tokens import sign
from app.integrations.oauth.base import OAuthProfile, OAuthProvider
from app.models.auth import LoginRequest, UserCreate, UserDocument
from app.models.catalog import ItemKind
from app.models.favorites import FavoriteDocument
from app.models.reports import ReportDocument, ReportReason
from app.repositories.users import StoredUser
from app.services import auth
from app.services.auth import AuthService, safe_next_path, username_candidates
from tests.fakes import (
    FakeFavoriteRepository,
    FakeReportRepository,
    FakeSessionRepository,
    FakeUserRepository,
)

PASSWORD = "password-1"  # noqa: S105


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, "/"),
        ("", "/"),
        ("/skills?q=x", "/skills?q=x"),
        ("https://evil.example", "/"),
        ("//evil.example", "/"),
        ("/\\evil.example", "/"),
        ("/ok\r\nSet-Cookie: x", "/"),
        ("/ok\tx", "/"),
        ("/X", "/X"),
        ("/" + "a" * 511, "/" + "a" * 511),
        ("/" + "a" * 512, "/"),
    ],
)
def test_safe_next_path(value: str | None, expected: str) -> None:
    assert safe_next_path(value) == expected


def test_username_candidates_are_valid_usernames() -> None:
    candidates = username_candidates("Ada.Lovelace+test")

    assert candidates[0] == "adalovelacetest"
    assert all(c.startswith("adalovelacetest-") for c in candidates[1:])
    assert username_candidates(None)[0] == "user"
    assert username_candidates("é")[0] == "user"
    assert username_candidates("ab")[0] == "abuser"
    assert len(username_candidates("x" * 100)[1]) <= 32
    assert username_candidates("x" * 100)[0] == "x" * 24


def test_username_suffixes_have_four_digits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth.secrets, "randbelow", lambda n: n - 1)

    assert username_candidates("ada")[1:] == ["ada-9999"] * 8


def test_clock_is_utc() -> None:
    assert auth._utcnow().tzinfo is UTC


async def test_sessions_expire() -> None:
    now = datetime(2026, 12, 1, tzinfo=UTC)
    clock = [now]
    service = AuthService(
        FakeUserRepository(),  # type: ignore[arg-type]
        FakeSessionRepository(),  # type: ignore[arg-type]
        session_ttl=timedelta(days=1),
        now=lambda: clock[0],
    )
    signed_in = await service.register(UserCreate(username="ada", password=PASSWORD))

    assert await service.current_user(signed_in.token) is not None
    clock[0] = now + timedelta(days=1, seconds=1)
    assert await service.current_user(signed_in.token) is None
    assert await service.current_user("unknown") is None
    assert await service.current_user(None) is None


async def test_oauth_only_accounts_cannot_sign_in_with_a_password() -> None:
    users = FakeUserRepository()
    service = AuthService(
        users,  # type: ignore[arg-type]
        FakeSessionRepository(),  # type: ignore[arg-type]
        session_ttl=timedelta(days=1),
    )
    signed_in = await service.register(UserCreate(username="ada", password=PASSWORD))
    users.users[signed_in.user.id] = users.users[signed_in.user.id].model_copy(
        update={"password_hash": None}
    )

    with pytest.raises(InvalidCredentialsError):
        await service.sign_in(LoginRequest(username="ada", password=PASSWORD))


async def test_deleting_an_account_erases_its_favorites() -> None:
    favorites = FakeFavoriteRepository()
    service = AuthService(
        FakeUserRepository(),  # type: ignore[arg-type]
        FakeSessionRepository(),  # type: ignore[arg-type]
        session_ttl=timedelta(days=1),
        favorites=favorites,  # type: ignore[arg-type]
    )
    signed_in = await service.register(UserCreate(username="ada", password=PASSWORD))
    now = datetime(2026, 12, 1, tzinfo=UTC)
    for user_id in [signed_in.user.id, "someone-else"]:
        await favorites.add(
            FavoriteDocument(user_id=user_id, kind=ItemKind.SKILL, item_id="s1", created_at=now)
        )

    await service.delete_account(signed_in.user.id)

    assert [f.user_id for f in favorites.favorites] == ["someone-else"]


async def test_deleting_an_account_erases_its_reports() -> None:
    reports = FakeReportRepository()
    service = AuthService(
        FakeUserRepository(),  # type: ignore[arg-type]
        FakeSessionRepository(),  # type: ignore[arg-type]
        session_ttl=timedelta(days=1),
        reports=reports,  # type: ignore[arg-type]
    )
    signed_in = await service.register(UserCreate(username="ada", password=PASSWORD))
    for user_id in [signed_in.user.id, "someone-else"]:
        await reports.save(
            ReportDocument(
                user_id=user_id,
                kind=ItemKind.SKILL,
                item_id="s1",
                item_name="pdf",
                repo_full_name="acme/tools",
                reason=ReportReason.BROKEN,
                created_at=NOW,
                updated_at=NOW,
            )
        )

    await service.delete_account(signed_in.user.id)

    assert [r.user_id for r in reports.documents] == ["someone-else"]


NOW = datetime(2026, 12, 1, tzinfo=UTC)
SECRET = "state-secret"  # noqa: S105


def _service(
    users: FakeUserRepository | None = None,
    sessions: FakeSessionRepository | None = None,
    *,
    provider: "RecordingProvider | None" = None,
    http: httpx.AsyncClient | None = None,
    now: datetime = NOW,
) -> AuthService:
    providers: dict[str, OAuthProvider] = {}
    if provider is not None:
        providers[provider.name] = provider
    client = http or httpx.AsyncClient()
    return AuthService(
        users or FakeUserRepository(),  # type: ignore[arg-type]
        sessions or FakeSessionRepository(),  # type: ignore[arg-type]
        session_ttl=timedelta(days=1),
        providers=providers,
        state_secret=SECRET,
        http_factory=lambda: client,
        now=lambda: now,
    )


class RecordingProvider(OAuthProvider):
    name: ClassVar[str] = "fake"
    label: ClassVar[str] = "Fake"
    authorize_endpoint: ClassVar[str] = "https://fake.example/authorize"
    token_endpoint: ClassVar[str] = "https://fake.example/token"  # noqa: S105
    scopes: ClassVar[tuple[str, ...]] = ("profile",)

    def __init__(self, profile: OAuthProfile | None = None) -> None:
        super().__init__("client", "secret")
        self.profile = profile or OAuthProfile(provider="fake", subject="sub-1")
        self.exchanges: list[tuple[httpx.AsyncClient, str, str, str]] = []
        self.fetches: list[tuple[httpx.AsyncClient, str]] = []

    async def exchange_code(
        self, http: httpx.AsyncClient, *, code: str, redirect_uri: str, code_verifier: str
    ) -> str:
        self.exchanges.append((http, code, redirect_uri, code_verifier))
        return "access-token"

    async def fetch_profile(self, http: httpx.AsyncClient, access_token: str) -> OAuthProfile:
        self.fetches.append((http, access_token))
        return self.profile


def _cookie(**overrides: Any) -> str:
    data: dict[str, Any] = {
        "provider": "fake",
        "state": "state-1",
        "verifier": "verifier-1",
        "next": "/skills",
        "exp": int(time.time()) + 60,
    }
    data.update(overrides)
    return sign({k: v for k, v in data.items() if v is not None}, SECRET)


async def _finish(service: AuthService, cookie: str) -> tuple[Any, str]:
    return await service.finish_oauth(
        "fake", code="code-1", state="state-1", state_cookie=cookie, redirect_uri="https://cb"
    )


async def test_register_records_the_first_login() -> None:
    users = FakeUserRepository()

    signed_in = await _service(users).register(UserCreate(username="Ada", password=PASSWORD))

    stored = users.users[signed_in.user.id]
    assert stored.username_key == "ada"
    assert stored.last_login_at == NOW


async def test_register_refuses_a_taken_username_with_a_clear_message() -> None:
    service = _service()
    await service.register(UserCreate(username="ada", password=PASSWORD))

    with pytest.raises(UsernameTakenError) as error:
        await service.register(UserCreate(username="ada", password=PASSWORD))

    assert error.value.message == "This username is already taken"


async def test_sign_in_records_the_login_time() -> None:
    users = FakeUserRepository()
    await _service(users).register(UserCreate(username="ada", password=PASSWORD))
    later = NOW + timedelta(hours=1)

    signed_in = await _service(users, now=later).sign_in(
        LoginRequest(username="ada", password=PASSWORD)
    )

    assert users.users[signed_in.user.id].last_login_at == later


class VanishingLoginRepository(FakeUserRepository):
    """`record_login` finds no user, as when the account is deleted mid-sign-in."""

    async def record_login(self, user_id: str, **_: Any) -> StoredUser | None:
        return None


async def test_sign_in_keeps_the_user_when_the_login_is_not_recorded() -> None:
    users = VanishingLoginRepository()
    service = _service(users)
    registered = await service.register(UserCreate(username="ada", password=PASSWORD))

    signed_in = await service.sign_in(LoginRequest(username="ada", password=PASSWORD))

    assert signed_in.user == registered.user


async def test_a_session_of_a_deleted_user_is_anonymous() -> None:
    users = FakeUserRepository()
    service = _service(users)
    signed_in = await service.register(UserCreate(username="ada", password=PASSWORD))
    users.users.clear()

    assert await service.current_user(signed_in.token) is None


async def test_deleting_an_account_ends_only_its_sessions() -> None:
    sessions = FakeSessionRepository()
    service = _service(sessions=sessions)
    ada = await service.register(UserCreate(username="ada", password=PASSWORD))
    bob = await service.register(UserCreate(username="bob", password=PASSWORD))

    await service.delete_account(ada.user.id)

    assert [s.user_id for s in sessions.sessions.values()] == [bob.user.id]


def test_oauth_state_is_24_random_bytes() -> None:
    service = _service(provider=RecordingProvider())

    start = service.start_oauth("fake", redirect_uri="https://cb", next_path="/skills")

    (state,) = parse_qs(urlparse(start.authorization_url).query)["state"]
    assert len(state) == 32  # 24 bytes in URL-safe base64


async def test_oauth_passes_the_code_verifier_and_token_to_the_provider() -> None:
    provider = RecordingProvider()
    http = httpx.AsyncClient()
    service = _service(provider=provider, http=http)

    _, next_path = await _finish(service, _cookie())

    assert provider.exchanges == [(http, "code-1", "https://cb", "verifier-1")]
    assert provider.fetches == [(http, "access-token")]
    assert next_path == "/skills"


@pytest.mark.parametrize(
    "cookie",
    [
        pytest.param({"provider": "other"}, id="other provider"),
        pytest.param({"state": 5}, id="state not text"),
        pytest.param({"state": "state-2"}, id="other state"),
        pytest.param({"exp": "soon"}, id="exp not a number"),
        pytest.param({"exp": 1}, id="expired"),
        pytest.param({"verifier": None}, id="no verifier"),
    ],
)
async def test_oauth_rejects_a_state_cookie_that_does_not_match(cookie: dict[str, Any]) -> None:
    provider = RecordingProvider()

    with pytest.raises(OAuthError) as error:
        await _finish(_service(provider=provider), _cookie(**cookie))

    assert error.value.message == "The sign-in expired or did not start here; please try again"
    assert provider.exchanges == []


async def test_oauth_state_expires_at_its_deadline(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(auth.time, "time", lambda: 1000.0)

    await _finish(_service(provider=RecordingProvider()), _cookie(exp=1000))

    monkeypatch.setattr(auth.time, "time", lambda: 1000.5)
    with pytest.raises(OAuthError):
        await _finish(_service(provider=RecordingProvider()), _cookie(exp=1000))


async def test_oauth_ignores_a_next_path_that_is_not_text() -> None:
    _, next_path = await _finish(_service(provider=RecordingProvider()), _cookie(next=5))

    assert next_path == "/"


PROFILE = OAuthProfile(
    provider="fake",
    subject="sub-1",
    email="ada@example.com",
    display_name="Ada",
    avatar_url="https://avatars.example/ada.png",
    username_hint="ada",
)


async def test_oauth_creates_an_account_from_the_profile() -> None:
    users = FakeUserRepository()
    service = _service(users, provider=RecordingProvider(PROFILE))

    signed_in, _ = await _finish(service, _cookie())

    assert signed_in.user.avatar_url == "https://avatars.example/ada.png"
    stored = users.users[signed_in.user.id]
    assert stored.display_name == "Ada"
    assert stored.avatar_url == "https://avatars.example/ada.png"
    assert stored.last_login_at == NOW
    assert [(i.provider, i.subject, i.email) for i in stored.identities] == [
        ("fake", "sub-1", "ada@example.com")
    ]


async def test_oauth_refreshes_the_linked_account() -> None:
    users = FakeUserRepository()
    await _finish(_service(users, provider=RecordingProvider(PROFILE)), _cookie())
    later = NOW + timedelta(days=2)
    renamed = OAuthProfile(
        provider="fake",
        subject="sub-1",
        display_name="Ada L.",
        avatar_url="https://avatars.example/new.png",
    )

    signed_in, _ = await _finish(
        _service(users, provider=RecordingProvider(renamed), now=later), _cookie()
    )

    assert len(users.users) == 1
    assert signed_in.user.display_name == "Ada L."
    assert signed_in.user.avatar_url == "https://avatars.example/new.png"
    assert users.users[signed_in.user.id].last_login_at == later


class RacingUserRepository(FakeUserRepository):
    """Another request creates the same OAuth account just before this one does."""

    def __init__(self, *, winner: bool) -> None:
        super().__init__()
        self.winner = winner

    async def create(self, document: UserDocument) -> StoredUser:
        if self.winner:
            await super().create(document.model_copy(update={"username": "first"}))
        raise ConflictError("This account is already linked to another user")


async def test_oauth_uses_the_account_created_by_a_concurrent_sign_in() -> None:
    users = RacingUserRepository(winner=True)

    signed_in, _ = await _finish(_service(users, provider=RecordingProvider(PROFILE)), _cookie())

    assert signed_in.user.username == "first"


async def test_oauth_reports_a_conflict_without_a_concurrent_account() -> None:
    service = _service(RacingUserRepository(winner=False), provider=RecordingProvider(PROFILE))

    with pytest.raises(ConflictError):
        await _finish(service, _cookie())


class FullUserRepository(FakeUserRepository):
    async def create(self, document: UserDocument) -> StoredUser:
        raise UsernameTakenError("This username is already taken")


async def test_oauth_gives_up_when_no_username_is_free() -> None:
    service = _service(FullUserRepository(), provider=RecordingProvider(PROFILE))

    with pytest.raises(OAuthError) as error:
        await _finish(service, _cookie())

    assert error.value.message == "Could not pick a username for the new account; please try again"
