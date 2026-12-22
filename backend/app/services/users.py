"""Managing accounts on behalf of the site's operator."""

from collections.abc import Callable
from datetime import UTC, datetime

from app.core.errors import NotFoundError
from app.core.permissions import Role
from app.models.auth import UserRead
from app.repositories.users import UserRepository
from app.services.auth import to_user_read


def _utcnow() -> datetime:
    return datetime.now(UTC)


class UserService:
    def __init__(self, users: UserRepository, *, now: Callable[[], datetime] = _utcnow) -> None:
        self._users = users
        self._now = now

    async def set_role(self, username: str, role: Role) -> UserRead:
        """Give an existing account a role. It applies from the user's next request."""
        user = await self._users.set_role(username, role, at=self._now())
        if user is None:
            raise NotFoundError(f"User '{username}' not found")
        return to_user_read(user)
