"""Data access for reports (`reports` collection)."""

from datetime import datetime

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import DESCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.reports import ReportDocument, ReportRead


def _read(document: MongoDocument) -> ReportRead:
    return ReportRead.model_validate({**document, "id": str(document["_id"])})


class ReportRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.REPORTS]

    async def save(self, document: ReportDocument) -> ReportRead:
        """Save a report. A signed-in user's replaces their earlier one on the same item, if any,
        keeps its `created_at` and is unread again."""
        fields = document.model_dump(mode="python", exclude_none=document.user_id is None)
        if document.user_id is None:
            result = await self._collection.insert_one(fields)
            return _read({**fields, "_id": result.inserted_id})
        key = {name: fields.pop(name) for name in ("user_id", "kind", "item_id")}
        created_at = fields.pop("created_at")
        saved = await self._collection.find_one_and_update(
            key,
            {"$set": fields, "$setOnInsert": {"created_at": created_at}},
            upsert=True,
            return_document=ReturnDocument.AFTER,
        )
        assert saved is not None  # noqa: S101 - an upsert always returns the document
        return _read(saved)

    async def list_newest(self, *, skip: int, limit: int) -> tuple[list[ReportRead], int]:
        """One page of reports, last sent first, and how many there are in all."""
        cursor = self._collection.find(
            projection={"user_id": False},
            sort=[("updated_at", DESCENDING), ("_id", DESCENDING)],
            skip=skip,
            limit=limit,
        )
        reports = [_read(document) async for document in cursor]
        return reports, await self._collection.count_documents({})

    async def set_read_at(self, report_id: str, read_at: datetime | None) -> bool:
        """Mark a report as read, or as unread with `None`. False when there is no such report."""
        try:
            object_id = ObjectId(report_id)
        except InvalidId:
            return False
        result = await self._collection.update_one(
            {"_id": object_id}, {"$set": {"read_at": read_at}}
        )
        return result.matched_count > 0

    async def delete_for_user(self, user_id: str) -> None:
        await self._collection.delete_many({"user_id": user_id})
