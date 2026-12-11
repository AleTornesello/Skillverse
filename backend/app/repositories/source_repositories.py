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

    async def missing(self, full_names: list[str]) -> list[str]:
        """The given full names that have no repository document."""
        cursor = self._collection.find({"full_name": {"$in": full_names}}, {"full_name": 1})
        existing = {str(doc["full_name"]) async for doc in cursor}
        return [name for name in full_names if name not in existing]

    async def list_stars(self) -> list[tuple[str, int]]:
        """`(full_name, stars)` of every repository."""
        cursor = self._collection.find({}, {"full_name": 1, "stars": 1})
        return [(str(doc["full_name"]), int(doc.get("stars", 0))) async for doc in cursor]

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
