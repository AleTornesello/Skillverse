"""Data access for indexed GitHub repositories (`repositories` collection)."""

from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.catalog import RepositoryDocument, RepositoryRead


class SourceRepositoryRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.REPOSITORIES]

    async def get(self, full_name: str) -> RepositoryRead | None:
        document = await self._collection.find_one({"full_name": full_name}, {"_id": 0})
        return None if document is None else RepositoryRead.model_validate(document)

    async def get_commit_sha(self, full_name: str) -> str | None:
        document = await self._collection.find_one({"full_name": full_name}, {"commit_sha": 1})
        return None if document is None else str(document["commit_sha"])

    async def upsert(self, document: RepositoryDocument) -> None:
        fields = document.model_dump(mode="python", exclude={"created_at"})
        await self._collection.update_one(
            {"full_name": document.full_name},
            {"$set": fields, "$setOnInsert": {"created_at": document.created_at}},
            upsert=True,
        )
