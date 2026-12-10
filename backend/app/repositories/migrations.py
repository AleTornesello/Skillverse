"""Data access for migration bookkeeping: which migrations ran, and who may run them now."""

from datetime import datetime, timedelta

from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.db import collections
from app.db.client import MongoDocument

_LOCK_ID = "migrations"


class MigrationStateRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._applied = db[collections.SCHEMA_MIGRATIONS]
        self._locks = db[collections.MIGRATION_LOCKS]

    async def applied_names(self) -> set[str]:
        return {str(doc["_id"]) async for doc in self._applied.find({}, {"_id": 1})}

    async def mark_applied(self, name: str, *, applied_at: datetime) -> None:
        await self._applied.update_one(
            {"_id": name}, {"$setOnInsert": {"applied_at": applied_at}}, upsert=True
        )

    async def try_acquire_lock(self, owner: str, *, now: datetime, lease: timedelta) -> bool:
        """Take the migration lock unless another owner holds an unexpired lease.

        The upsert only matches an expired (or missing) lock. When a live lock exists the
        upsert tries to insert a second document with the same `_id` and fails, so exactly one
        caller wins even when several start at the same moment.
        """
        try:
            await self._locks.update_one(
                {"_id": _LOCK_ID, "expires_at": {"$lte": now}},
                {"$set": {"owner": owner, "acquired_at": now, "expires_at": now + lease}},
                upsert=True,
            )
        except DuplicateKeyError:
            return False
        return True

    async def release_lock(self, owner: str) -> None:
        await self._locks.delete_one({"_id": _LOCK_ID, "owner": owner})
