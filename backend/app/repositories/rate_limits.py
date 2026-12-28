"""Counters behind rate limits (`rate_limits` collection)."""

from datetime import datetime

from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument


class RateLimitRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.RATE_LIMITS]

    async def hit(self, key: str, *, expires_at: datetime) -> int:
        """Count one more use of `key` and return how many there are. A new counter is deleted
        by MongoDB once `expires_at` passes."""
        document = await self._collection.find_one_and_update(
            {"key": key},
            {"$inc": {"count": 1}, "$setOnInsert": {"expires_at": expires_at}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        return int(document["count"]) if document else 1
