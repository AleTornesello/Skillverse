"""Data access for scanner runs (`index_jobs` collection)."""

from datetime import datetime

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.index_job import (
    IndexJobDocument,
    IndexJobRead,
    IndexJobStats,
    IndexJobStatus,
    ScanProgress,
)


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
        progress: ScanProgress,
        error: str | None,
        finished_at: datetime,
    ) -> None:
        await self._collection.update_one(
            {"_id": ObjectId(job_id)},
            {
                "$set": {
                    "status": status.value,
                    "stats": stats.model_dump(),
                    "progress": progress.model_dump(),
                    "error": error,
                    "finished_at": finished_at,
                    "updated_at": finished_at,
                }
            },
        )

    async def find_last_finished(self, statuses: list[IndexJobStatus]) -> IndexJobRead | None:
        """The most recently finished job whose status is one of `statuses`."""
        document = await self._collection.find_one(
            {"status": {"$in": [s.value for s in statuses]}, "finished_at": {"$ne": None}},
            sort=[("finished_at", DESCENDING)],
            projection={"_id": False, "status": True, "started_at": True, "finished_at": True},
        )
        return None if document is None else IndexJobRead.model_validate(document)

    async def find_last_progress(self) -> ScanProgress:
        """Where the most recently finished job stopped (the start, if there is none)."""
        finished = [s.value for s in IndexJobStatus if s is not IndexJobStatus.RUNNING]
        document = await self._collection.find_one(
            {"status": {"$in": finished}, "finished_at": {"$ne": None}},
            sort=[("finished_at", DESCENDING)],
            projection={"_id": False, "progress": True},
        )
        return ScanProgress.model_validate((document or {}).get("progress") or {})
