"""Repository tests against a real MongoDB (`skillverse_test`), skipped when none is reachable.

Run `docker compose up mongo` (or set MONGODB_URI) to include them.
"""

from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from pymongo import AsyncMongoClient
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.core.config import Settings
from app.db.client import MongoDocument
from app.db.indexes import ensure_indexes
from app.models.catalog import CatalogItemDocument, ItemKind, ModelFamily, Tool
from app.repositories.items import ItemFilter, ItemRepository, ItemSort

NOW = datetime(2026, 12, 1, tzinfo=UTC)
TEST_DB = "skillverse_test"


@pytest.fixture
async def db() -> AsyncIterator[AsyncDatabase[MongoDocument]]:
    settings = Settings(mongodb_db_name=TEST_DB)
    client: AsyncMongoClient[MongoDocument] = AsyncMongoClient(
        settings.mongodb_uri, tz_aware=True, serverSelectionTimeoutMS=500
    )
    try:
        await client.admin.command("ping")
    except PyMongoError:
        await client.close()
        pytest.skip("MongoDB is not reachable")
    await client.drop_database(TEST_DB)
    database = client[TEST_DB]
    await ensure_indexes(database)
    try:
        yield database
    finally:
        await client.drop_database(TEST_DB)
        await client.close()


def doc(name: str, category: str, sha: str = "sha1", age: int = 0) -> CatalogItemDocument:
    at = NOW - timedelta(days=age)
    return CatalogItemDocument(
        name=name,
        description=f"{name} helps with testing",
        category=category,
        tags=["testing"],
        tool=Tool.CLAUDE_CODE,
        model_family=ModelFamily.CLAUDE,
        model="sonnet",
        frontmatter={},
        body="body",
        repo_full_name="acme/tools",
        path=f"{name}.md",
        commit_sha=sha,
        html_url="https://github.com/acme/tools",
        indexed_at=at,
        created_at=at,
        updated_at=at,
    )


async def test_item_repository_round_trip(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.AGENT)
    await repo.upsert(doc("beta", "qa"))
    await repo.upsert(doc("alpha", "qa", age=2))
    await repo.upsert(doc("gamma", "bug-hunting"))
    await repo.upsert(doc("beta", "qa"))  # upsert by (repo_full_name, path): no duplicate

    items, total = await repo.find(ItemFilter(category="qa"), sort=ItemSort.NAME, skip=0, limit=10)
    assert [i.name for i in items] == ["alpha", "beta"]
    assert total == 2

    recent, _ = await repo.find(ItemFilter(), sort=ItemSort.RECENT, skip=0, limit=1)
    assert recent[0].name in {"beta", "gamma"}

    by_category, _ = await repo.find(
        ItemFilter(repo_full_name="acme/tools"), sort=ItemSort.CATEGORY, skip=0, limit=10
    )
    assert [i.name for i in by_category] == ["gamma", "alpha", "beta"]

    searched, _ = await repo.find(ItemFilter(q="gamma"), sort=ItemSort.RELEVANCE, skip=0, limit=5)
    assert [i.name for i in searched] == ["gamma"]

    full = await repo.get(items[0].id)
    assert full is not None
    assert full.body == "body"


async def test_category_counts_and_stale_removal(db: AsyncDatabase[MongoDocument]) -> None:
    repo = ItemRepository(db, ItemKind.SKILL)
    await repo.upsert(doc("a", "qa"))
    await repo.upsert(doc("b", "qa"))
    await repo.upsert(doc("c", "docs", sha="old"))

    rows, total = await repo.category_counts(None, skip=0, limit=10)
    assert rows == [("docs", 1), ("qa", 2)]
    assert total == 2

    assert await repo.delete_stale("acme/tools", "sha1") == 1
    assert await repo.count_for_repository("acme/tools") == 2
    assert await repo.get("not-an-object-id") is None
