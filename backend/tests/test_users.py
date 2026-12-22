from datetime import UTC, datetime

import pytest

from app import set_role as cli
from app.core.config import Settings
from app.core.errors import NotFoundError
from app.core.permissions import Permission, Role, permissions_of
from app.models.auth import UserDocument, UserRead
from app.services import users as users_module
from app.services.auth import to_user_read
from app.services.users import UserService
from tests.fakes import FakeUserRepository

NOW = datetime(2026, 12, 1, tzinfo=UTC)
LATER = datetime(2026, 12, 2, tzinfo=UTC)


def user_doc(username: str) -> UserDocument:
    return UserDocument(
        username=username, username_key=username.lower(), created_at=NOW, updated_at=NOW
    )


def test_admins_can_do_everything_a_user_can() -> None:
    assert permissions_of(Role.USER) == {Permission.FAVORITES_MANAGE, Permission.ACCOUNT_DELETE}
    assert permissions_of(Role.ADMIN) == set(Permission)
    assert Permission.INDEX_JOBS_READ not in permissions_of(Role.USER)


async def test_set_role_promotes_and_demotes() -> None:
    users = FakeUserRepository()
    ada = await users.create(user_doc("Ada"))
    service = UserService(users, now=lambda: LATER)  # type: ignore[arg-type]

    promoted = await service.set_role("ada", Role.ADMIN)

    assert promoted.role is Role.ADMIN
    assert users.users[ada.id].role is Role.ADMIN
    assert users.users[ada.id].updated_at == LATER
    assert (await service.set_role("ada", Role.USER)).role is Role.USER


async def test_set_role_needs_an_existing_user() -> None:
    service = UserService(FakeUserRepository())  # type: ignore[arg-type]

    with pytest.raises(NotFoundError, match="nobody"):
        await service.set_role("nobody", Role.ADMIN)


def test_users_clock_is_utc() -> None:
    assert users_module._utcnow().tzinfo is UTC


def test_command_sets_the_role(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> None:
    calls: list[tuple[str, Role]] = []

    async def fake_set_role(_: Settings, username: str, role: Role) -> UserRead:
        calls.append((username, role))
        if username != "ada":
            raise NotFoundError(f"User '{username}' not found")
        stored = await FakeUserRepository().create(user_doc(username))
        return to_user_read(stored.model_copy(update={"role": role}))

    monkeypatch.setattr(cli, "get_settings", lambda: settings)
    monkeypatch.setattr(cli, "set_role", fake_set_role)

    assert cli.main(["ada", "admin"]) == 0
    assert cli.main(["nobody", "user"]) == 1
    assert calls == [("ada", Role.ADMIN), ("nobody", Role.USER)]
    with pytest.raises(SystemExit):
        cli.main(["ada", "owner"])
