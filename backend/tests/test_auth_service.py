from datetime import UTC, datetime, timedelta

import pytest

from app.core.errors import InvalidCredentialsError
from app.models.auth import LoginRequest, UserCreate
from app.services.auth import AuthService, safe_next_path, username_candidates
from tests.fakes import FakeSessionRepository, FakeUserRepository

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
