"""All MongoDB index definitions live here and are created idempotently at startup."""

from pymongo import ASCENDING, DESCENDING, TEXT, IndexModel
from pymongo.asynchronous.database import AsyncDatabase

from app.db import collections
from app.db.client import MongoDocument


def _stars_indexes(direction: int) -> list[IndexModel]:
    order = [("repo_stars", direction), ("last_activity_at", DESCENDING), ("_id", ASCENDING)]
    return [
        IndexModel([("is_primary", ASCENDING), ("category", ASCENDING), *order]),
        IndexModel([("is_primary", ASCENDING), *order]),
    ]


def _item_indexes() -> list[IndexModel]:
    # Lists only show primary copies (`is_primary`), so it leads every listing index.
    return [
        # Unique key for upserts.
        IndexModel([("repo_full_name", ASCENDING), ("path", ASCENDING)], unique=True),
        # Repository detail page: items of one repo grouped by category, sorted by name.
        IndexModel(
            [
                ("repo_full_name", ASCENDING),
                ("is_primary", ASCENDING),
                ("category", ASCENDING),
                ("name", ASCENDING),
            ]
        ),
        # Browse by category (and the category facet), sorted by name or recency.
        IndexModel([("is_primary", ASCENDING), ("category", ASCENDING), ("name", ASCENDING)]),
        # Browse by sub-category in the default order (most popular), and the counts per category
        # and sub-category. Other orders sort the few items of one sub-category in memory.
        IndexModel(
            [
                ("is_primary", ASCENDING),
                ("category", ASCENDING),
                ("subcategory", ASCENDING),
                ("repo_stars", DESCENDING),
                ("last_activity_at", DESCENDING),
                ("_id", ASCENDING),
            ]
        ),
        IndexModel(
            [("is_primary", ASCENDING), ("category", ASCENDING), ("indexed_at", DESCENDING)]
        ),
        IndexModel(
            [
                ("is_primary", ASCENDING),
                ("model_families", ASCENDING),
                ("category", ASCENDING),
                ("name", ASCENDING),
            ]
        ),
        IndexModel([("is_primary", ASCENDING), ("name", ASCENDING)]),
        IndexModel([("is_primary", ASCENDING), ("indexed_at", DESCENDING)]),
        # "Last updated" filter and sort, within a category or across all of them.
        IndexModel(
            [("is_primary", ASCENDING), ("category", ASCENDING), ("last_activity_at", DESCENDING)]
        ),
        IndexModel([("is_primary", ASCENDING), ("last_activity_at", DESCENDING)]),
        # "Minimum stars" filter and both popularity sorts (stars, then last update), within a
        # category or across all of them. `_id` ends the keys, as it ends the sort, so each index
        # gives the whole order; the update runs newest first both ways, so each direction needs
        # its own.
        *_stars_indexes(DESCENDING),
        *_stars_indexes(ASCENDING),
        # Full-text search.
        IndexModel(
            [("name", TEXT), ("description", TEXT), ("tags", TEXT)],
            weights={"name": 10, "tags": 5, "description": 1},
            name="item_text",
        ),
    ]


# Collection name -> indexes. Every query pattern that filters or sorts needs an entry here.
INDEXES: dict[str, list[IndexModel]] = {
    collections.SKILLS: _item_indexes(),
    collections.AGENTS: _item_indexes(),
    collections.WORKFLOWS: _item_indexes(),
    collections.REPOSITORIES: [
        IndexModel([("full_name", ASCENDING)], unique=True),
        # Most starred repositories (stats page).
        IndexModel([("stars", DESCENDING), ("full_name", ASCENDING)]),
        # Clean-up of repositories left without items.
        IndexModel(
            [
                ("skills_count", ASCENDING),
                ("agents_count", ASCENDING),
                ("workflows_count", ASCENDING),
            ]
        ),
    ],
    collections.INDEX_JOBS: [
        IndexModel([("started_at", DESCENDING)]),
        # Last finished scan (shown in the web app's top bar).
        IndexModel([("status", ASCENDING), ("finished_at", DESCENDING)]),
    ],
    collections.SCAN_QUERIES: [
        # The same query twice would only spend the rate limit. Lists follow `_id`.
        IndexModel([("query", ASCENDING)], unique=True),
    ],
    collections.USERS: [
        # Sign-in by username, case-insensitive.
        IndexModel([("username_key", ASCENDING)], unique=True),
        # Sign-in through an OAuth provider. Partial, so accounts without any linked provider
        # do not collide on a missing key.
        IndexModel(
            [("identities.provider", ASCENDING), ("identities.subject", ASCENDING)],
            unique=True,
            partialFilterExpression={"identities.subject": {"$exists": True}},
        ),
    ],
    collections.SESSIONS: [
        IndexModel([("token_hash", ASCENDING)], unique=True),
        # Expired sessions are deleted by MongoDB.
        IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0),
        # Account deletion ends all of the user's sessions.
        IndexModel([("user_id", ASCENDING)]),
    ],
    collections.FAVORITES: [
        # One favorite per user and item; also serves the favorites filter (ids of one kind).
        IndexModel(
            [("user_id", ASCENDING), ("kind", ASCENDING), ("item_id", ASCENDING)], unique=True
        ),
        # The account page's list, newest first, of every kind or of one; account deletion.
        IndexModel([("user_id", ASCENDING), ("created_at", DESCENDING)]),
        IndexModel([("user_id", ASCENDING), ("kind", ASCENDING), ("created_at", DESCENDING)]),
    ],
    collections.REPORTS: [
        # One report per user and item; also serves account deletion. Partial, as anonymous
        # reports have no `user_id` and must not collide.
        IndexModel(
            [("user_id", ASCENDING), ("kind", ASCENDING), ("item_id", ASCENDING)],
            unique=True,
            partialFilterExpression={"user_id": {"$exists": True}},
        ),
        # The admins' list, last sent first.
        IndexModel([("updated_at", DESCENDING), ("_id", DESCENDING)]),
    ],
    collections.RATE_LIMITS: [
        IndexModel([("key", ASCENDING)], unique=True),
        # Past counters are deleted by MongoDB.
        IndexModel([("expires_at", ASCENDING)], expireAfterSeconds=0),
    ],
}


async def ensure_indexes(db: AsyncDatabase[MongoDocument]) -> None:
    for collection, indexes in INDEXES.items():
        if indexes:
            await db[collection].create_indexes(indexes)
