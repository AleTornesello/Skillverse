"""Copy each repository's GitHub star count onto its skills and agents (`repo_stars`), so item
lists can filter on it. New scans set it as they index. Idempotent. Applied automatically at
start-up (see `app.services.migrations`).
"""

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.models.catalog import ItemKind
from app.repositories.items import ItemRepository
from app.repositories.source_repositories import SourceRepositoryRepository


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    items = [ItemRepository(db, kind) for kind in ItemKind]
    for full_name, stars in await SourceRepositoryRepository(db).list_stars():
        for repository in items:
            await repository.set_repo_stars(full_name, stars)
