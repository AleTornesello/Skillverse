"""Keep the text of the queries picked for past scans, instead of their positions.

`search_params.queries` held indexes in `GITHUB_SCAN_QUERIES`, which mean nothing now that admins
add and remove queries. The job's own `queries` has the same ones as text.

Idempotent: scans that already hold texts are left untouched. Applied automatically at start-up
(see `app.services.migrations`).
"""

import logging

from pymongo.asynchronous.database import AsyncDatabase

from app.db.client import MongoDocument
from app.repositories.index_jobs import IndexJobRepository

logger = logging.getLogger("migrations.0012")


async def migrate(db: AsyncDatabase[MongoDocument]) -> None:
    updated = await IndexJobRepository(db).name_picked_queries()
    logger.info("picked queries named", extra={"index_jobs": updated})
