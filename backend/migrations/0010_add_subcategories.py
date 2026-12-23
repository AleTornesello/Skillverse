"""Store every item's sub-category, derived from its name like the category
(`app.services.subcategories`).

Idempotent: items already in the right category and sub-category are left untouched. Applied
automatically at start-up (see `app.services.migrations`).
"""

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.models.catalog import ItemKind
from app.repositories.items import ItemRepository
from app.services.category_refresh import refresh_categories


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    await refresh_categories({kind: ItemRepository(db, kind) for kind in ItemKind})
