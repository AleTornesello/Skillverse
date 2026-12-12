"""Group identical skills/agents of a repository into one listed item.

Adds `content_hash` to items indexed before it existed, then computes `is_primary`,
`variants` and `model_families` for every item, and refreshes the repositories' item counts.
Idempotent: running it again recomputes the same values. Applied automatically at start-up
(see `app.services.migrations`); to run it by hand:

    cd backend && uv run python migrations/0001_group_identical_items.py
"""

import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pymongo import UpdateOne
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import get_settings
from app.core.logging import configure_logging
from app.db.client import MongoDocument, create_client, get_database
from app.db.collections import REPOSITORIES
from app.db.indexes import ensure_indexes
from app.integrations.github.parsers import content_hash
from app.models.catalog import ItemKind
from app.repositories.items import ItemRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.grouping import regroup

logger = logging.getLogger("migrations.0001")
_COLLECTIONS = {ItemKind.SKILL: "skills", ItemKind.AGENT: "agents"}


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    for name in _COLLECTIONS.values():
        cursor = db[name].find({"content_hash": {"$exists": False}}, {"name": 1, "body": 1})
        updates = [
            UpdateOne(
                {"_id": doc["_id"]},
                {"$set": {"content_hash": content_hash(doc["name"], doc.get("body", ""))}},
            )
            async for doc in cursor
        ]
        if updates:
            await db[name].bulk_write(updates, ordered=False)
        logger.info("content hashes added", extra={"collection": name, "count": len(updates)})

    items = {kind: ItemRepository(db, kind) for kind in ItemKind}
    await regroup(items, None)

    repositories = SourceRepositoryRepository(db)
    async for repo in db[REPOSITORIES].find({}, {"full_name": 1}):
        full_name = str(repo["full_name"])
        await repositories.update_counts(
            full_name,
            skills=await items[ItemKind.SKILL].count_for_repository(full_name),
            agents=await items[ItemKind.AGENT].count_for_repository(full_name),
            workflows=await items[ItemKind.WORKFLOW].count_for_repository(full_name),
        )
    logger.info("items grouped")


async def main() -> None:
    settings = get_settings()
    configure_logging(settings.log_level)
    client = create_client(settings)
    try:
        db = get_database(client, settings)
        await ensure_indexes(db)
        await migrate(db)
    finally:
        await client.close()


if __name__ == "__main__":
    asyncio.run(main())
