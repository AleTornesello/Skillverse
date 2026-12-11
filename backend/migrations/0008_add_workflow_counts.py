"""Give every repository a `workflows_count` of 0, now that GitHub Agentic Workflows are indexed.

Without it, `delete_empty` (which matches `workflows_count: 0`) would never remove a repository
stored before workflows existed. Also drops the two-key counts index, replaced by one that ends
with `workflows_count`. Idempotent. Applied automatically at start-up (see
`app.services.migrations`).
"""

import logging

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.repositories.source_repositories import SourceRepositoryRepository

logger = logging.getLogger("migrations.0008")
OLD_COUNTS_INDEX = "skills_count_1_agents_count_1"


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    repositories = SourceRepositoryRepository(db)
    updated = await repositories.fill_missing_workflow_counts()
    dropped = await repositories.drop_index_if_exists(OLD_COUNTS_INDEX)
    logger.info("workflow counts added", extra={"repositories": updated, "index_dropped": dropped})
