"""Mark skills and agents under `.github/`, `.cursor/` and `.opencode/` as made for that tool.

Sets `tool` and `model_family` on those items, then regroups every repository so merged items
and their `model_families` reflect it. Idempotent. Applied automatically at start-up (see
`app.services.migrations`).
"""

import logging

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.models.catalog import ItemKind, ModelFamily, Tool
from app.repositories.items import ItemRepository
from app.services.grouping import regroup

logger = logging.getLogger("migrations.0002")

# Path pattern (a folder segment anywhere in the path) -> tool and model family.
TOOL_FOLDERS: dict[str, tuple[Tool, ModelFamily]] = {
    r"(^|/)\.github/": (Tool.GITHUB_COPILOT, ModelFamily.COPILOT),
    r"(^|/)\.cursor/": (Tool.CURSOR, ModelFamily.CURSOR),
    r"(^|/)\.opencode/": (Tool.OPENCODE, ModelFamily.OPENCODE),
}
_COLLECTIONS = ("skills", "agents")


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    for pattern, (tool, family) in TOOL_FOLDERS.items():
        update = {"tool": tool.value, "model_family": family.value}
        for name in _COLLECTIONS:
            result = await db[name].update_many({"path": {"$regex": pattern}}, {"$set": update})
            logger.info(
                "items marked",
                extra={"collection": name, "tool": tool.value, "count": result.modified_count},
            )
    await regroup({kind: ItemRepository(db, kind) for kind in ItemKind}, None)
