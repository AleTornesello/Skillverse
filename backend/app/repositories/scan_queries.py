"""Data access for the scan queries (`scan_queries` collection)."""

from collections.abc import Iterable
from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.errors import ScanQueryExistsError
from app.db import collections
from app.db.client import MongoDocument
from app.models.scan_queries import ScanQueryDocument, ScanQueryRead

# Oldest first. The order must not change by itself: scans compare the whole list with the one a
# repository was indexed with.
_ORDER = [("_id", ASCENDING)]


def _read(document: MongoDocument) -> ScanQueryRead:
    return ScanQueryRead.model_validate({**document, "id": str(document["_id"])})


def _object_id(query_id: str) -> ObjectId | None:
    try:
        return ObjectId(query_id)
    except InvalidId:
        return None


class ScanQueryRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.SCAN_QUERIES]

    async def list_all(self) -> list[ScanQueryRead]:
        """Every query, disabled ones included, oldest first."""
        return [_read(document) async for document in self._collection.find(sort=_ORDER)]

    async def list_page(self, *, skip: int, limit: int) -> tuple[list[ScanQueryRead], int]:
        """One page of queries, oldest first, and how many there are in all."""
        cursor = self._collection.find(sort=_ORDER, skip=skip, limit=limit)
        queries = [_read(document) async for document in cursor]
        return queries, await self._collection.count_documents({})

    async def create(self, document: ScanQueryDocument) -> ScanQueryRead:
        """Insert a query. Raises `ScanQueryExistsError` when it is already there."""
        fields = document.model_dump(mode="python")
        try:
            result = await self._collection.insert_one(fields)
        except DuplicateKeyError as exc:
            raise ScanQueryExistsError("This query already exists") from exc
        return _read({**fields, "_id": result.inserted_id})

    async def update(self, query_id: str, fields: dict[str, Any]) -> ScanQueryRead | None:
        """Set `fields` on a query; `None` when there is no such query. Raises
        `ScanQueryExistsError` when its new text is another query's."""
        try:
            document = await self._collection.find_one_and_update(
                {"_id": _object_id(query_id)},
                {"$set": fields},
                return_document=ReturnDocument.AFTER,
            )
        except DuplicateKeyError as exc:
            raise ScanQueryExistsError("This query already exists") from exc
        return None if document is None else _read(document)

    async def delete(self, query_id: str) -> bool:
        """False when there is no such query."""
        result = await self._collection.delete_one({"_id": _object_id(query_id)})
        return result.deleted_count > 0

    async def add_missing(self, queries: Iterable[str], *, now: datetime) -> None:
        """Add the queries that are not there yet, enabled and in the order given."""
        for query in queries:
            document = ScanQueryDocument(query=query, created_at=now, updated_at=now)
            await self._collection.update_one(
                {"query": query}, {"$setOnInsert": document.model_dump(mode="python")}, upsert=True
            )
