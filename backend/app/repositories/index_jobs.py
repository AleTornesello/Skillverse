"""Data access for scanner runs (`index_jobs` collection)."""

from datetime import datetime

from bson import ObjectId
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.index_job import IndexJobDocument, IndexJobStats, IndexJobStatus


class IndexJobRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.INDEX_JOBS]

    async def create(self, document: IndexJobDocument) -> str:
        result = await self._collection.insert_one(document.model_dump(mode="python"))
        return str(result.inserted_id)

    async def finish(
        self,
        job_id: str,
        *,
        status: IndexJobStatus,
        stats: IndexJobStats,
        error: str | None,
        finished_at: datetime,
    ) -> None:
        await self._collection.update_one(
            {"_id": ObjectId(job_id)},
            {
                "$set": {
                    "status": status.value,
                    "stats": stats.model_dump(),
                    "error": error,
                    "finished_at": finished_at,
                    "updated_at": finished_at,
                }
            },
        )
