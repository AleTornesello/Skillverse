"""Data access for indexed skills and agents (`skills` / `agents` collections)."""

from dataclasses import dataclass
from enum import StrEnum
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ASCENDING, DESCENDING, UpdateOne
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument
from app.models.catalog import (
    CatalogItemDocument,
    CatalogItemRead,
    CatalogItemSummary,
    ItemGrouping,
    ItemKind,
    ItemVariant,
    ModelFamily,
    Tool,
)

_COLLECTION_BY_KIND = {ItemKind.SKILL: collections.SKILLS, ItemKind.AGENT: collections.AGENTS}

# Fields left out of list responses: the definition text can be large.
_SUMMARY_PROJECTION = {"body": 0, "frontmatter": 0, "commit_sha": 0}


class ItemSort(StrEnum):
    RELEVANCE = "relevance"
    NAME = "name"
    RECENT = "recent"
    CATEGORY = "category"


@dataclass(frozen=True)
class ItemFilter:
    category: str | None = None
    model_family: ModelFamily | None = None
    repo_full_name: str | None = None
    q: str | None = None

    def to_query(self) -> MongoDocument:
        # Identical copies of an item are listed once, through their primary copy.
        query: MongoDocument = {"is_primary": True}
        if self.category is not None:
            query["category"] = self.category
        if self.model_family is not None:
            query["model_families"] = self.model_family.value
        if self.repo_full_name is not None:
            query["repo_full_name"] = self.repo_full_name
        if self.q:
            query["$text"] = {"$search": self.q}
        return query


@dataclass(frozen=True)
class StoredVariant:
    """An item's identity and source, as needed to group identical copies."""

    item_id: str
    repo_full_name: str
    content_hash: str
    variant: ItemVariant


def _parse_object_id(value: str) -> ObjectId | None:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def _with_id(document: MongoDocument, kind: ItemKind) -> dict[str, Any]:
    return {**document, "id": str(document["_id"]), "kind": kind.value}


class ItemRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument], kind: ItemKind) -> None:
        self._kind = kind
        self._collection = db[_COLLECTION_BY_KIND[kind]]

    async def find(
        self, item_filter: ItemFilter, *, sort: ItemSort, skip: int, limit: int
    ) -> tuple[list[CatalogItemSummary], int]:
        query = item_filter.to_query()
        projection: MongoDocument = dict(_SUMMARY_PROJECTION)
        sort_spec: list[tuple[str, Any]]
        if sort is ItemSort.RELEVANCE and item_filter.q:
            projection["score"] = {"$meta": "textScore"}
            sort_spec = [("score", {"$meta": "textScore"}), ("_id", ASCENDING)]
        elif sort is ItemSort.CATEGORY:
            sort_spec = [("category", ASCENDING), ("name", ASCENDING), ("_id", ASCENDING)]
        elif sort is ItemSort.RECENT:
            sort_spec = [("indexed_at", DESCENDING), ("_id", ASCENDING)]
        else:
            sort_spec = [("name", ASCENDING), ("_id", ASCENDING)]

        cursor = self._collection.find(query, projection).sort(sort_spec).skip(skip).limit(limit)
        documents = await cursor.to_list()
        total = await self._collection.count_documents(query)
        items = [CatalogItemSummary.model_validate(_with_id(doc, self._kind)) for doc in documents]
        return items, total

    async def get(self, item_id: str) -> CatalogItemRead | None:
        object_id = _parse_object_id(item_id)
        if object_id is None:
            return None
        document = await self._collection.find_one({"_id": object_id})
        if document is None:
            return None
        return CatalogItemRead.model_validate(_with_id(document, self._kind))

    async def category_counts(
        self, model_family: ModelFamily | None, *, skip: int, limit: int
    ) -> tuple[list[tuple[str, int]], int]:
        match: MongoDocument = {"is_primary": True}
        if model_family is not None:
            match["model_families"] = model_family.value
        pipeline: list[MongoDocument] = [
            {"$match": match},
            {"$group": {"_id": "$category", "count": {"$sum": 1}}},
            {"$sort": {"_id": 1}},
            {
                "$facet": {
                    "items": [{"$skip": skip}, {"$limit": limit}],
                    "total": [{"$count": "value"}],
                }
            },
        ]
        cursor = await self._collection.aggregate(pipeline)
        results = await cursor.to_list()
        facet = results[0] if results else {"items": [], "total": []}
        total = facet["total"][0]["value"] if facet["total"] else 0
        return [(str(row["_id"]), int(row["count"])) for row in facet["items"]], total

    async def upsert(self, document: CatalogItemDocument) -> None:
        fields = document.model_dump(mode="python", exclude={"created_at"})
        await self._collection.update_one(
            {"repo_full_name": document.repo_full_name, "path": document.path},
            {"$set": fields, "$setOnInsert": {"created_at": document.created_at}},
            upsert=True,
        )

    async def delete_stale(self, repo_full_name: str, commit_sha: str) -> int:
        """Remove items of a repository that were not seen at `commit_sha` (deleted files)."""
        result = await self._collection.delete_many(
            {"repo_full_name": repo_full_name, "commit_sha": {"$ne": commit_sha}}
        )
        return result.deleted_count

    async def set_tool_by_path(self, path_pattern: str, tool: Tool, family: ModelFamily) -> int:
        """Set `tool` and `model_family` on every item whose path matches the regex."""
        result = await self._collection.update_many(
            {"path": {"$regex": path_pattern}},
            {"$set": {"tool": tool.value, "model_family": family.value}},
        )
        return result.modified_count

    async def set_model_family(self, item_ids: list[str], family: ModelFamily) -> int:
        object_ids = [oid for oid in map(_parse_object_id, item_ids) if oid is not None]
        if not object_ids:
            return 0
        result = await self._collection.update_many(
            {"_id": {"$in": object_ids}}, {"$set": {"model_family": family.value}}
        )
        return result.modified_count

    async def list_names(self) -> list[tuple[str, str, str]]:
        """`(id, name, category)` of every item, to re-derive categories from names."""
        cursor = self._collection.find({}, {"name": 1, "category": 1})
        return [
            (str(doc["_id"]), str(doc["name"]), str(doc.get("category", "")))
            async for doc in cursor
        ]

    async def set_category(self, item_ids: list[str], category: str) -> int:
        object_ids = [oid for oid in map(_parse_object_id, item_ids) if oid is not None]
        if not object_ids:
            return 0
        result = await self._collection.update_many(
            {"_id": {"$in": object_ids}}, {"$set": {"category": category}}
        )
        return result.modified_count

    async def list_paths(self) -> list[tuple[str, str, str]]:
        """`(id, repo_full_name, path)` of every item, for clean-ups done outside MongoDB."""
        cursor = self._collection.find({}, {"repo_full_name": 1, "path": 1})
        return [
            (str(doc["_id"]), str(doc["repo_full_name"]), str(doc["path"])) async for doc in cursor
        ]

    async def delete_many(self, item_ids: list[str]) -> int:
        object_ids = [oid for oid in map(_parse_object_id, item_ids) if oid is not None]
        if not object_ids:
            return 0
        result = await self._collection.delete_many({"_id": {"$in": object_ids}})
        return result.deleted_count

    async def count_for_repository(self, repo_full_name: str) -> int:
        """Number of distinct items (identical copies count once)."""
        return await self._collection.count_documents(
            {"repo_full_name": repo_full_name, "is_primary": True}
        )

    async def list_variants(self, repo_full_name: str | None = None) -> list[StoredVariant]:
        """Every stored copy, of one repository or of all of them."""
        query: MongoDocument = {} if repo_full_name is None else {"repo_full_name": repo_full_name}
        projection = {"content_hash": 1, "path": 1, "html_url": 1, "tool": 1}
        projection |= {"model_family": 1, "model": 1, "repo_full_name": 1}
        cursor = self._collection.find(query, projection).sort("_id", ASCENDING)
        return [
            StoredVariant(
                item_id=str(doc["_id"]),
                repo_full_name=str(doc["repo_full_name"]),
                # Documents indexed before grouping existed have no hash: keep them apart by path.
                content_hash=str(
                    doc.get("content_hash") or f"{doc['repo_full_name']}:{doc['path']}"
                ),
                variant=ItemVariant.model_validate(doc),
            )
            async for doc in cursor
        ]

    async def apply_grouping(self, grouping: dict[str, ItemGrouping]) -> None:
        """Store, per item id, whether it is the primary copy and its variants."""
        updates = [
            UpdateOne({"_id": object_id}, {"$set": group.model_dump(mode="python")})
            for item_id, group in grouping.items()
            if (object_id := _parse_object_id(item_id)) is not None
        ]
        if updates:
            await self._collection.bulk_write(updates, ordered=False)
