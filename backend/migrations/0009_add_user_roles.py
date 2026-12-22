"""Give every account created before roles existed the `user` role.

Accounts that already have a role, such as admins, keep it. Idempotent. Applied automatically at
start-up (see `app.services.migrations`).
"""

import logging

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.repositories.users import UserRepository

logger = logging.getLogger("migrations.0009")


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    updated = await UserRepository(db).fill_missing_roles()
    logger.info("user roles added", extra={"users": updated})
