"""Gives an existing account a role and exits. This is how the first admin is made.

    uv run python -m app.set_role ada admin
    uv run python -m app.set_role ada user     # back to a normal user

Exit code is 0 when the role is set, and 1 when there is no such user.
"""

import argparse
import asyncio
import logging
import sys

from app.core.config import Settings, get_settings
from app.core.errors import NotFoundError
from app.core.logging import configure_logging
from app.core.permissions import Role
from app.db.client import create_client, get_database
from app.models.auth import UserRead
from app.repositories.users import UserRepository
from app.services.users import UserService

logger = logging.getLogger("app.set_role")


async def set_role(settings: Settings, username: str, role: Role) -> UserRead:
    client = create_client(settings)
    try:
        return await UserService(UserRepository(get_database(client, settings))).set_role(
            username, role
        )
    finally:
        await client.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Give an existing account a role.")
    parser.add_argument("username")
    parser.add_argument("role", type=Role, choices=list(Role))
    args = parser.parse_args(argv)

    settings = get_settings()
    configure_logging(settings.log_level)
    try:
        user = asyncio.run(set_role(settings, args.username, args.role))
    except NotFoundError as exc:
        logger.error(exc.message)
        return 1
    logger.info("role set", extra={"user_id": user.id, "role": user.role.value})
    return 0


if __name__ == "__main__":
    sys.exit(main())
