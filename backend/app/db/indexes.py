"""All MongoDB index definitions live here and are created idempotently at startup."""

from pymongo import IndexModel
from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument

# Collection name -> indexes. Every query pattern that filters or sorts needs an entry here.
INDEXES: dict[str, list[IndexModel]] = {}


async def ensure_indexes(db: AsyncDatabase[MongoDocument]) -> None:
    for collection, indexes in INDEXES.items():
        if indexes:
            await db[collection].create_indexes(indexes)
