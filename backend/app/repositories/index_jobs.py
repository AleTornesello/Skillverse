"""Data access for scanner runs (`index_jobs` collection)."""

from datetime import datetime

from bson import ObjectId
from pymongo import DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.index_job import (
    IndexJobDetailRead,
    IndexJobDocument,
    IndexJobRead,
    IndexJobStats,
    IndexJobStatus,
    QueryTrace,
    ScanProgress,
)


def _detail(document: MongoDocument) -> IndexJobDetailRead:
    # Scans stored before progress was kept have none.
    pending = (document.get("progress") or {}).get("pending_repositories") or []
    return IndexJobDetailRead(
        id=str(document["_id"]),
        status=document["status"],
        search_params=document.get("search_params"),
        stats=document["stats"],
        repositories_pending=len(pending),
        query_traces=document.get("query_traces") or [],
        error=document.get("error"),
        started_at=document["started_at"],
        finished_at=document.get("finished_at"),
    )


class IndexJobRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.INDEX_JOBS]

    async def create(self, document: IndexJobDocument) -> str:
        result = await self._collection.insert_one(document.model_dump(mode="python"))
        return str(result.inserted_id)

    async def save_query_traces(self, job_id: str, traces: list[QueryTrace]) -> None:
        await self._collection.update_one(
            {"_id": ObjectId(job_id)},
            {"$set": {"query_traces": [trace.model_dump(mode="python") for trace in traces]}},
        )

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

    async def has_running_since(self, since: datetime) -> bool:
        """Whether a job started after `since` has not finished."""
        document = await self._collection.find_one(
            {"started_at": {"$gt": since}, "status": IndexJobStatus.RUNNING.value},
            projection={"_id": True},
        )
        return document is not None

    async def find_last_finished(self, statuses: list[IndexJobStatus]) -> IndexJobRead | None:
        """The most recently finished job whose status is one of `statuses`."""
        document = await self._collection.find_one(
            {"status": {"$in": [s.value for s in statuses]}, "finished_at": {"$ne": None}},
            sort=[("finished_at", DESCENDING)],
            projection={"_id": False, "status": True, "started_at": True, "finished_at": True},
        )
        return None if document is None else IndexJobRead.model_validate(document)

    async def list_newest(self, *, skip: int, limit: int) -> tuple[list[IndexJobDetailRead], int]:
        """One page of jobs of any status, last started first, and how many there are in all."""
        cursor = self._collection.find(
            projection={"queries": False, "progress.positions": False},
            sort=[("started_at", DESCENDING)],
            skip=skip,
            limit=limit,
        )
        jobs = [_detail(document) async for document in cursor]
        return jobs, await self._collection.count_documents({})

    async def name_picked_queries(self) -> int:
        """Replace the indexes that older jobs hold in `search_params.queries` with the text of
        the queries they searched. Returns how many jobs changed."""
        result = await self._collection.update_many(
            {"search_params.queries": {"$type": "number"}},
            [{"$set": {"search_params.queries": "$queries"}}],
        )
        return result.modified_count

    async def find_last_progress(self) -> ScanProgress:
        """Where the most recently finished job stopped (the start, if there is none)."""
        finished = [s.value for s in IndexJobStatus if s is not IndexJobStatus.RUNNING]
        document = await self._collection.find_one(
            {"status": {"$in": finished}, "finished_at": {"$ne": None}},
            sort=[("finished_at", DESCENDING)],
            projection={"_id": False, "progress": True},
        )
        return ScanProgress.model_validate((document or {}).get("progress") or {})
