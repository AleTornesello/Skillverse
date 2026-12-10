"""MongoDB client lifecycle. Only repositories should use the database handle."""

from typing import Any

from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings

type MongoDocument = dict[str, Any]


def create_client(settings: Settings) -> AsyncMongoClient[MongoDocument]:
    # The client connects lazily, so creating it does not require a running server.
    return AsyncMongoClient(settings.mongodb_uri, tz_aware=True)


def get_database(
    client: AsyncMongoClient[MongoDocument], settings: Settings
) -> AsyncDatabase[MongoDocument]:
    return client[settings.mongodb_db_name]
