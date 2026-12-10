"""Re-derive every item's model family: a SKILL.md outside a known tool folder is no longer
assumed to be made for Claude, so items that only got Claude that way become `unknown`.

Idempotent. Applied automatically at start-up (see `app.services.migrations`).
"""

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.models.catalog import ItemKind
from app.repositories.items import ItemRepository
from app.services.model_families import refresh_model_families


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    await refresh_model_families({kind: ItemRepository(db, kind) for kind in ItemKind})
