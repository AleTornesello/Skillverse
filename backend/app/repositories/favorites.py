"""Data access for favorites (`favorites` collection)."""

from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.catalog import ItemKind
from app.models.favorites import FavoriteDocument


class FavoriteRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.FAVORITES]

    async def add(self, document: FavoriteDocument) -> None:
        """Save a favorite; saving it again keeps its original `created_at`."""
        key = {
            "user_id": document.user_id,
            "kind": document.kind.value,
            "item_id": document.item_id,
        }
        await self._collection.update_one(
            key, {"$setOnInsert": {"created_at": document.created_at}}, upsert=True
        )

    async def remove(self, user_id: str, kind: ItemKind, item_id: str) -> None:
        await self._collection.delete_one(
            {"user_id": user_id, "kind": kind.value, "item_id": item_id}
        )

    async def list_for_user(
        self, user_id: str, kind: ItemKind | None = None
    ) -> list[FavoriteDocument]:
        """A user's favorites, newest first."""
        query: MongoDocument = {"user_id": user_id}
        if kind is not None:
            query["kind"] = kind.value
        cursor = self._collection.find(query, {"_id": False}).sort("created_at", DESCENDING)
        return [FavoriteDocument.model_validate(doc) async for doc in cursor]

    async def item_ids(self, user_id: str, kind: ItemKind) -> list[str]:
        """Ids of a user's favorite items of one kind."""
        cursor = self._collection.find(
            {"user_id": user_id, "kind": kind.value}, {"_id": False, "item_id": True}
        )
        return [str(doc["item_id"]) async for doc in cursor]

    async def count(self, user_id: str) -> int:
        return await self._collection.count_documents({"user_id": user_id})

    async def delete_for_user(self, user_id: str) -> None:
        await self._collection.delete_many({"user_id": user_id})
