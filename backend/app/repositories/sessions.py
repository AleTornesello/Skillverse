"""Data access for sign-in sessions (`sessions` collection)."""

from datetime import datetime

from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.auth import SessionDocument


class SessionRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.SESSIONS]

    async def create(self, document: SessionDocument) -> None:
        await self._collection.insert_one(document.model_dump(mode="python"))

    async def find_active(self, token_hash: str, *, now: datetime) -> SessionDocument | None:
        """The session with this token hash, unless it expired (the TTL index deletes expired
        sessions only about once a minute, so expiry is checked here too)."""
        document = await self._collection.find_one(
            {"token_hash": token_hash, "expires_at": {"$gt": now}}, projection={"_id": False}
        )
        return None if document is None else SessionDocument.model_validate(document)

    async def delete(self, token_hash: str) -> None:
        await self._collection.delete_one({"token_hash": token_hash})

    async def delete_for_user(self, user_id: str) -> None:
        await self._collection.delete_many({"user_id": user_id})
