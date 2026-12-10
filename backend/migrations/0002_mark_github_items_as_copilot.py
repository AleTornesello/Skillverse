"""Mark every skill and agent under a `.github/` folder as a GitHub Copilot one.

Sets `tool` to `github-copilot` and `model_family` to `copilot` on those items, then regroups
every repository so merged items and their `model_families` reflect it. Idempotent. Applied
automatically at start-up (see `app.services.migrations`).
"""

import logging

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.models.catalog import ItemKind, ModelFamily, Tool
from app.repositories.items import ItemRepository
from app.services.grouping import regroup

logger = logging.getLogger("migrations.0002")

# A `.github` path segment anywhere in the file's path.
GITHUB_PATH_PATTERN = r"(^|/)\.github/"
_COLLECTIONS = ("skills", "agents")


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    update = {"tool": Tool.GITHUB_COPILOT.value, "model_family": ModelFamily.COPILOT.value}
    for name in _COLLECTIONS:
        result = await db[name].update_many(
            {"path": {"$regex": GITHUB_PATH_PATTERN}}, {"$set": update}
        )
        logger.info(
            "items marked as copilot", extra={"collection": name, "count": result.modified_count}
        )
    await regroup({kind: ItemRepository(db, kind) for kind in ItemKind}, None)
