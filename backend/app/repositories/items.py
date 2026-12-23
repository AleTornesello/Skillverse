"""Data access for indexed items (`skills` / `agents` / `workflows` collections)."""

import re
from dataclasses import dataclass
from datetime import UTC, datetime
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

_COLLECTION_BY_KIND = {
    ItemKind.SKILL: collections.SKILLS,
    ItemKind.AGENT: collections.AGENTS,
    ItemKind.WORKFLOW: collections.WORKFLOWS,
}

# Fields left out of list responses: the definition text can be large.
_SUMMARY_PROJECTION = {"body": 0, "frontmatter": 0, "commit_sha": 0}


class ItemSort(StrEnum):
    RELEVANCE = "relevance"
    NAME = "name"
    RECENT = "recent"
    # Most recently changed on GitHub first; items whose date is unknown come last.
    UPDATED = "updated"
    # By the stars of the item's repository, most or fewest first; on equal stars, the most
    # recently updated first (unknown dates last).
    STARS_DESC = "stars_desc"
    STARS_ASC = "stars_asc"
    CATEGORY = "category"


@dataclass(frozen=True)
class ItemFilter:
    category: str | None = None
    # Slugs repeat across categories, so it only makes sense together with `category`.
    subcategory: str | None = None
    model_family: ModelFamily | None = None
    repo_full_name: str | None = None
    # An owner (`acme`) or a full name (`acme/tools`), matched case-insensitively like GitHub.
    repository: str | None = None
    # Bounds on `last_activity_at`; items whose date is unknown never match a bound.
    updated_after: datetime | None = None
    updated_before: datetime | None = None
    # Only items of repositories with at least this many GitHub stars.
    min_stars: int | None = None
    q: str | None = None
    # Only these items (e.g. a user's favorites); `None` for any item, empty for none.
    item_ids: tuple[str, ...] | None = None

    def to_query(self) -> MongoDocument:
        # Identical copies of an item are listed once, through their primary copy.
        query: MongoDocument = {"is_primary": True}
        if self.category is not None:
            query["category"] = self.category
        if self.subcategory is not None:
            query["subcategory"] = self.subcategory
        if self.model_family is not None:
            query["model_families"] = self.model_family.value
        if self.repo_full_name is not None:
            query["repo_full_name"] = self.repo_full_name
        if self.repository:
            # Anchored, so the `repo_full_name` index bounds the scan; the end anchors the name
            # (`acme/tools` must not match `acme/tools-extra`) or the owner (`acme/...`).
            end = "$" if "/" in self.repository else "/"
            pattern = f"^{re.escape(self.repository)}{end}"
            query["repo_full_name"] = {"$regex": pattern, "$options": "i"}
        activity: MongoDocument = {}
        if self.updated_after is not None:
            activity["$gte"] = self.updated_after
        if self.updated_before is not None:
            activity["$lt"] = self.updated_before
        if activity:
            query["last_activity_at"] = activity
        if self.min_stars:
            query["repo_stars"] = {"$gte": self.min_stars}
        if self.q:
            query["$text"] = {"$search": self.q}
        if self.item_ids is not None:
            object_ids = [oid for oid in map(_parse_object_id, self.item_ids) if oid is not None]
            query["_id"] = {"$in": object_ids}
        return query


@dataclass(frozen=True)
class StoredVariant:
    """An item's identity and source, as needed to group identical copies."""

    item_id: str
    repo_full_name: str
    content_hash: str
    variant: ItemVariant


@dataclass(frozen=True)
class FileActivity:
    """What a rescan needs to know to reuse a file's last commit date instead of fetching it."""

    blob_sha: str | None
    last_commit_at: datetime | None


@dataclass(frozen=True)
class CategoryCount:
    slug: str
    count: int
    # Items per sub-category slug; empty when the category is not divided.
    subcategories: dict[str, int]


@dataclass(frozen=True)
class CollectionStats:
    """Counts over the listed (primary) items of one kind, for the stats page."""

    total: int
    categories: dict[str, int]
    model_families: dict[str, int]
    # Per tool, items with at least one copy written for it.
    tools: dict[str, int]
    # Per workflow engine (`None` when the workflow names none); empty for other kinds.
    engines: dict[str | None, int]
    # Items whose files changed at or after each of the requested times, in the same order.
    updated_since: list[int]
    # Items first indexed in each week (keyed by the Monday 00:00 UTC that starts it).
    added_by_week: dict[datetime, int]


def _counts(rows: list[MongoDocument]) -> dict[Any, int]:
    return {row["_id"]: int(row["count"]) for row in rows}


def _group_count(field: str | MongoDocument) -> MongoDocument:
    return {"$group": {"_id": field, "count": {"$sum": 1}}}


# Groups documents by the week their `created_at` falls in (weeks start on Monday, UTC).
WEEK_OF_CREATION: MongoDocument = {
    "$dateTrunc": {"date": "$created_at", "unit": "week", "startOfWeek": "monday"}
}


def week_counts(rows: list[MongoDocument]) -> dict[datetime, int]:
    """`{week start: count}` from `_group_count(WEEK_OF_CREATION)` rows (UTC, tz-aware)."""
    counts: dict[datetime, int] = {}
    for row in rows:
        week = row["_id"]
        if isinstance(week, datetime):
            week = week if week.tzinfo else week.replace(tzinfo=UTC)
            counts[week] = counts.get(week, 0) + int(row["count"])
    return counts


@dataclass(frozen=True)
class MissingActivity:
    """An item whose last commit date has not been fetched yet."""

    item_id: str
    path: str


def _parse_object_id(value: str) -> ObjectId | None:
    try:
        return ObjectId(value)
    except (InvalidId, TypeError):
        return None


def _sort_spec(sort: ItemSort, *, relevance: bool) -> list[tuple[str, int]]:
    """Sort keys of a listing; `_id` last keeps pages stable when the other keys tie.

    For relevance, `score` must hold the text score (projected or added by the query).
    """
    if relevance:
        return [("score", DESCENDING), ("_id", ASCENDING)]
    if sort is ItemSort.CATEGORY:
        return [("category", ASCENDING), ("name", ASCENDING), ("_id", ASCENDING)]
    if sort is ItemSort.RECENT:
        return [("indexed_at", DESCENDING), ("_id", ASCENDING)]
    if sort is ItemSort.UPDATED:
        return [("last_activity_at", DESCENDING), ("_id", ASCENDING)]
    if sort is ItemSort.STARS_DESC:
        return [("repo_stars", DESCENDING), ("last_activity_at", DESCENDING), ("_id", ASCENDING)]
    if sort is ItemSort.STARS_ASC:
        return [("repo_stars", ASCENDING), ("last_activity_at", DESCENDING), ("_id", ASCENDING)]
    return [("name", ASCENDING), ("_id", ASCENDING)]


def _with_id(document: MongoDocument, kind: ItemKind) -> dict[str, Any]:
    return {**document, "id": str(document["_id"]), "kind": kind.value}


class ItemRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument], kind: ItemKind) -> None:
        self._kind = kind
        self._collection = db[_COLLECTION_BY_KIND[kind]]

    async def find(
        self,
        item_filter: ItemFilter,
        *,
        sort: ItemSort,
        skip: int,
        limit: int,
        per_repo: int | None = None,
    ) -> tuple[list[CatalogItemSummary], int]:
        """One page of items; with `per_repo`, results are spread across repositories.

        Spreading lists items in rounds: each round holds at most `per_repo` items of every
        repository, in the requested order, so one large repository cannot fill a whole page.
        """
        query = item_filter.to_query()
        relevance = sort is ItemSort.RELEVANCE and bool(item_filter.q)
        sort_spec = _sort_spec(sort, relevance=relevance)
        if per_repo is None:
            projection: MongoDocument = dict(_SUMMARY_PROJECTION)
            find_sort: list[tuple[str, Any]] = list(sort_spec)
            if relevance:
                projection["score"] = {"$meta": "textScore"}
                find_sort[0] = ("score", {"$meta": "textScore"})
            cursor = self._collection.find(query, projection).sort(find_sort).skip(skip)
            documents = await cursor.limit(limit).to_list()
        else:
            documents = await self._find_spread(query, sort_spec, relevance, skip, limit, per_repo)
        total = await self._collection.count_documents(query)
        items = [CatalogItemSummary.model_validate(_with_id(doc, self._kind)) for doc in documents]
        return items, total

    async def _find_spread(
        self,
        query: MongoDocument,
        sort_spec: list[tuple[str, int]],
        relevance: bool,
        skip: int,
        limit: int,
        per_repo: int,
    ) -> list[MongoDocument]:
        order = dict(sort_spec)
        pipeline: list[MongoDocument] = [{"$match": query}]
        if relevance:
            pipeline.append({"$addFields": {"score": {"$meta": "textScore"}}})
        # Rank items within their repository by the full sort order. `$setWindowFields` can't do
        # this: `$documentNumber` accepts a single sort key, and ties need the `_id` key too.
        pipeline += [
            {"$sort": order},
            {"$project": _SUMMARY_PROJECTION},
            {"$group": {"_id": "$repo_full_name", "items": {"$push": "$$ROOT"}}},
            {"$unwind": {"path": "$items", "includeArrayIndex": "repo_rank"}},
            {"$set": {"items.repo_round": {"$floor": {"$divide": ["$repo_rank", per_repo]}}}},
            {"$replaceRoot": {"newRoot": "$items"}},
            {"$sort": {"repo_round": ASCENDING, **order}},
            {"$skip": skip},
            {"$limit": limit},
            {"$project": {"repo_round": 0}},
        ]
        cursor = await self._collection.aggregate(pipeline, allowDiskUse=True)
        return await cursor.to_list()

    async def get(self, item_id: str) -> CatalogItemRead | None:
        object_id = _parse_object_id(item_id)
        if object_id is None:
            return None
        document = await self._collection.find_one({"_id": object_id})
        if document is None:
            return None
        return CatalogItemRead.model_validate(_with_id(document, self._kind))

    async def get_many(self, item_ids: list[str]) -> dict[str, CatalogItemSummary]:
        """The items that still exist among `item_ids`, by id (copies included)."""
        object_ids = [oid for oid in map(_parse_object_id, item_ids) if oid is not None]
        if not object_ids:
            return {}
        cursor = self._collection.find({"_id": {"$in": object_ids}}, _SUMMARY_PROJECTION)
        return {
            str(doc["_id"]): CatalogItemSummary.model_validate(_with_id(doc, self._kind))
            async for doc in cursor
        }

    async def category_counts(
        self, item_filter: ItemFilter, *, skip: int, limit: int
    ) -> tuple[list[CategoryCount], int]:
        """Categories holding at least one item that matches the filter, with how many in all
        and in each sub-category."""
        pipeline: list[MongoDocument] = [
            {"$match": item_filter.to_query()},
            _group_count({"category": "$category", "subcategory": "$subcategory"}),
            {
                "$group": {
                    "_id": "$_id.category",
                    "count": {"$sum": "$count"},
                    "subcategories": {"$push": {"slug": "$_id.subcategory", "count": "$count"}},
                }
            },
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
        categories = [
            CategoryCount(
                slug=str(row["_id"]),
                count=int(row["count"]),
                subcategories={
                    str(sub["slug"]): int(sub["count"])
                    for sub in row["subcategories"]
                    if sub.get("slug")
                },
            )
            for row in facet["items"]
        ]
        return categories, total

    async def stats(self, updated_since: list[datetime]) -> CollectionStats:
        """Totals of the listed items, in one pass over them."""
        totals: MongoDocument = {"_id": None, "count": {"$sum": 1}}
        for index, since in enumerate(updated_since):
            # A missing date sorts before every date, so it never counts as recent.
            recent = {"$cond": [{"$gte": ["$last_activity_at", since]}, 1, 0]}
            totals[f"since_{index}"] = {"$sum": recent}
        facets: MongoDocument = {
            "totals": [{"$group": totals}],
            "categories": [_group_count("$category")],
            "model_families": [{"$unwind": "$model_families"}, _group_count("$model_families")],
            "tools": [{"$unwind": "$tools"}, _group_count("$tools")],
            "added": [_group_count(WEEK_OF_CREATION)],
        }
        if self._kind is ItemKind.WORKFLOW:
            facets["engines"] = [_group_count("$engine")]
        pipeline: list[MongoDocument] = [
            {"$match": {"is_primary": True}},
            {
                "$project": {
                    "category": 1,
                    "model_families": 1,
                    "last_activity_at": 1,
                    "created_at": 1,
                    # Items stored before variants existed only have their own tool.
                    "tools": {"$setUnion": [{"$ifNull": ["$variants.tool", []]}, ["$tool"]]},
                    "engine": {"$ifNull": ["$workflow.engine", None]},
                }
            },
            {"$facet": facets},
        ]
        cursor = await self._collection.aggregate(pipeline, allowDiskUse=True)
        results = await cursor.to_list()
        facet = results[0] if results else {}
        row = (facet.get("totals") or [{}])[0]
        return CollectionStats(
            total=int(row.get("count", 0)),
            categories=_counts(facet.get("categories", [])),
            model_families=_counts(facet.get("model_families", [])),
            tools=_counts(facet.get("tools", [])),
            engines=_counts(facet.get("engines", [])),
            updated_since=[int(row.get(f"since_{i}", 0)) for i in range(len(updated_since))],
            added_by_week=week_counts(facet.get("added", [])),
        )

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

    async def list_names(self) -> list[tuple[str, str, str, str | None]]:
        """`(id, name, category, subcategory)` of every item, to re-derive both from names."""
        cursor = self._collection.find({}, {"name": 1, "category": 1, "subcategory": 1})
        return [
            (
                str(doc["_id"]),
                str(doc["name"]),
                str(doc.get("category", "")),
                doc.get("subcategory"),
            )
            async for doc in cursor
        ]

    async def set_repo_stars(self, repo_full_name: str, stars: int) -> int:
        """Copy a repository's star count onto all of its items."""
        result = await self._collection.update_many(
            {"repo_full_name": repo_full_name, "repo_stars": {"$ne": stars}},
            {"$set": {"repo_stars": stars}},
        )
        return result.modified_count

    async def set_category(
        self, item_ids: list[str], category: str, subcategory: str | None
    ) -> int:
        object_ids = [oid for oid in map(_parse_object_id, item_ids) if oid is not None]
        if not object_ids:
            return 0
        result = await self._collection.update_many(
            {"_id": {"$in": object_ids}},
            {"$set": {"category": category, "subcategory": subcategory}},
        )
        return result.modified_count

    async def file_activity(self, repo_full_name: str) -> dict[str, FileActivity]:
        """Per path, the stored blob id and last commit date of a repository's items."""
        cursor = self._collection.find(
            {"repo_full_name": repo_full_name}, {"path": 1, "blob_sha": 1, "last_commit_at": 1}
        )
        return {
            str(doc["path"]): FileActivity(
                blob_sha=doc.get("blob_sha"), last_commit_at=doc.get("last_commit_at")
            )
            async for doc in cursor
        }

    async def list_missing_activity(self, repo_full_name: str) -> list[MissingActivity]:
        """Items of a repository whose last commit date is unknown (e.g. indexed before it was
        stored), so a scan can fill it in without re-indexing the repository."""
        cursor = self._collection.find(
            {"repo_full_name": repo_full_name, "last_commit_at": None},
            {"path": 1},
        )
        return [
            MissingActivity(item_id=str(doc["_id"]), path=str(doc["path"])) async for doc in cursor
        ]

    async def set_last_commit_at(self, item_id: str, last_commit_at: datetime) -> None:
        object_id = _parse_object_id(item_id)
        if object_id is not None:
            await self._collection.update_one(
                {"_id": object_id}, {"$set": {"last_commit_at": last_commit_at}}
            )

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

    async def repository_names(self) -> list[str]:
        """Full names of the repositories that hold at least one item."""
        return [str(name) for name in await self._collection.distinct("repo_full_name")]

    async def count_for_repository(self, repo_full_name: str) -> int:
        """Number of distinct items (identical copies count once)."""
        return await self._collection.count_documents(
            {"repo_full_name": repo_full_name, "is_primary": True}
        )

    async def list_variants(self, repo_full_name: str | None = None) -> list[StoredVariant]:
        """Every stored copy, of one repository or of all of them."""
        query: MongoDocument = {} if repo_full_name is None else {"repo_full_name": repo_full_name}
        projection = {"content_hash": 1, "path": 1, "html_url": 1, "tool": 1}
        projection |= {"model_family": 1, "model": 1, "repo_full_name": 1, "last_commit_at": 1}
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
