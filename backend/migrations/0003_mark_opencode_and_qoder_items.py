"""Mark every skill and agent under `.opencode/` as opencode and under `.qoder/` as Qoder.

Sets `tool` and `model_family` on those items, then regroups every repository so merged items
and their `model_families` reflect it. Idempotent. Applied automatically at start-up (see
`app.services.migrations`).
"""

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.models.catalog import ItemKind, ModelFamily, Tool
from app.repositories.items import ItemRepository
from app.services.tool_folders import mark_tool_folders

TOOL_FOLDERS: dict[str, tuple[Tool, ModelFamily]] = {
    ".opencode": (Tool.OPENCODE, ModelFamily.OPENCODE),
    ".qoder": (Tool.QODER, ModelFamily.QODER),
}


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    await mark_tool_folders({kind: ItemRepository(db, kind) for kind in ItemKind}, TOOL_FOLDERS)
