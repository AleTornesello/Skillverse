"""Re-derive every item's category from its name: categories now come from a fixed taxonomy
(`app.services.categories`) instead of each file's own `category:` frontmatter. Names that do
not clearly match a category become `uncategorized`.

Idempotent: items already in the right category are left untouched. Applied automatically at
start-up (see `app.services.migrations`).
"""

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.models.catalog import ItemKind
from app.repositories.items import ItemRepository
from app.services.category_refresh import refresh_categories


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    await refresh_categories({kind: ItemRepository(db, kind) for kind in ItemKind})
