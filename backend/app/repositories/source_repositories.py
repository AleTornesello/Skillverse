"""Data access for indexed GitHub repositories (`repositories` collection)."""

from dataclasses import dataclass
from datetime import datetime

from pymongo import ASCENDING, DESCENDING
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.catalog import RepositoryDocument, RepositoryRead
from app.models.stats import RepositoryStats
from app.repositories.items import WEEK_OF_CREATION, week_counts

_STATS_PROJECTION = {
    "_id": 0,
    "full_name": 1,
    "stars": 1,
    "language": 1,
    "skills_count": 1,
    "agents_count": 1,
    "workflows_count": 1,
}


@dataclass(frozen=True)
class RepositoriesSummary:
    """Totals over every indexed repository, for the stats page."""

    total: int
    owners: int
    stars: int
    # Most common main languages, most repositories first.
    languages: list[tuple[str, int]]
    # Repositories holding the most items, most first.
    largest: list[RepositoryStats]
    # Repositories first indexed in each week (keyed by the Monday 00:00 UTC that starts it).
    added_by_week: dict[datetime, int]


class SourceRepositoryRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.REPOSITORIES]

    async def get(self, full_name: str) -> RepositoryRead | None:
        document = await self._collection.find_one({"full_name": full_name}, {"_id": 0})
        return None if document is None else RepositoryRead.model_validate(document)

    async def missing(self, full_names: list[str]) -> list[str]:
        """The given full names that have no repository document."""
        cursor = self._collection.find({"full_name": {"$in": full_names}}, {"full_name": 1})
        existing = {str(doc["full_name"]) async for doc in cursor}
        return [name for name in full_names if name not in existing]

    async def list_stars(self) -> list[tuple[str, int]]:
        """`(full_name, stars)` of every repository."""
        cursor = self._collection.find({}, {"full_name": 1, "stars": 1})
        return [(str(doc["full_name"]), int(doc.get("stars", 0))) async for doc in cursor]

    async def most_starred(self, limit: int) -> list[RepositoryStats]:
        cursor = self._collection.find({}, _STATS_PROJECTION)
        cursor = cursor.sort([("stars", DESCENDING), ("full_name", ASCENDING)]).limit(limit)
        return [RepositoryStats.model_validate(document) async for document in cursor]

    async def summary(self, *, limit: int) -> RepositoriesSummary:
        """Counts, the `limit` most common languages and the `limit` largest repositories."""
        items_count = {
            "$add": ["$skills_count", "$agents_count", {"$ifNull": ["$workflows_count", 0]}]
        }
        pipeline: list[MongoDocument] = [
            {
                "$facet": {
                    "totals": [
                        {
                            "$group": {
                                "_id": None,
                                "count": {"$sum": 1},
                                "stars": {"$sum": "$stars"},
                                "owners": {"$addToSet": "$owner"},
                            }
                        },
                        {"$project": {"count": 1, "stars": 1, "owners": {"$size": "$owners"}}},
                    ],
                    "languages": [
                        {"$match": {"language": {"$type": "string"}}},
                        {"$group": {"_id": "$language", "count": {"$sum": 1}}},
                        {"$sort": {"count": DESCENDING, "_id": ASCENDING}},
                        {"$limit": limit},
                    ],
                    # Sorted on a computed field: no index can serve it, but the collection
                    # holds one small document per repository.
                    "largest": [
                        {"$addFields": {"items_count": items_count}},
                        {
                            "$sort": {
                                "items_count": DESCENDING,
                                "stars": DESCENDING,
                                "full_name": ASCENDING,
                            }
                        },
                        {"$limit": limit},
                        {"$project": _STATS_PROJECTION},
                    ],
                    "added": [{"$group": {"_id": WEEK_OF_CREATION, "count": {"$sum": 1}}}],
                }
            }
        ]
        cursor = await self._collection.aggregate(pipeline)
        results = await cursor.to_list()
        facet = results[0] if results else {}
        totals = (facet.get("totals") or [{}])[0]
        return RepositoriesSummary(
            total=int(totals.get("count", 0)),
            owners=int(totals.get("owners", 0)),
            stars=int(totals.get("stars", 0)),
            languages=[(str(row["_id"]), int(row["count"])) for row in facet.get("languages", [])],
            largest=[RepositoryStats.model_validate(doc) for doc in facet.get("largest", [])],
            added_by_week=week_counts(facet.get("added", [])),
        )

    async def get_index_state(self, full_name: str) -> tuple[str, list[str]] | None:
        """The commit and scan queries the repository was last indexed with."""
        document = await self._collection.find_one(
            {"full_name": full_name}, {"commit_sha": 1, "scan_queries": 1}
        )
        if document is None:
            return None
        return str(document["commit_sha"]), [str(q) for q in document.get("scan_queries", [])]

    async def update_counts(
        self, full_name: str, *, skills: int, agents: int, workflows: int
    ) -> None:
        await self._collection.update_one(
            {"full_name": full_name},
            {
                "$set": {
                    "skills_count": skills,
                    "agents_count": agents,
                    "workflows_count": workflows,
                }
            },
        )

    async def fill_missing_workflow_counts(self) -> int:
        """Set `workflows_count` to 0 on repositories stored before workflows were indexed."""
        result = await self._collection.update_many(
            {"workflows_count": {"$exists": False}}, {"$set": {"workflows_count": 0}}
        )
        return result.modified_count

    async def drop_index_if_exists(self, name: str) -> bool:
        """Drop an index that is no longer defined in `app.db.indexes`."""
        existing = {str(index["name"]) async for index in await self._collection.list_indexes()}
        if name not in existing:
            return False
        await self._collection.drop_index(name)
        return True

    async def delete_empty(self, full_names: list[str]) -> int:
        """Remove the given repositories that no longer contain any skill, agent or workflow."""
        result = await self._collection.delete_many(
            {
                "full_name": {"$in": full_names},
                "skills_count": 0,
                "agents_count": 0,
                "workflows_count": 0,
            }
        )
        return result.deleted_count

    async def upsert(self, document: RepositoryDocument) -> None:
        fields = document.model_dump(mode="python", exclude={"created_at"})
        await self._collection.update_one(
            {"full_name": document.full_name},
            {"$set": fields, "$setOnInsert": {"created_at": document.created_at}},
            upsert=True,
        )
