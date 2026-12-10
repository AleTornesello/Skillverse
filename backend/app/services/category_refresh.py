"""Re-derives the category of stored items after the naming rules change."""

import logging
from collections import defaultdict

from app.models.catalog import ItemKind
from app.repositories.items import ItemRepository
from app.services.categories import categorize

logger = logging.getLogger(__name__)


async def refresh_categories(repos: dict[ItemKind, ItemRepository]) -> None:
    """Recompute every item's category from its stored name; only changed items are written."""
    for kind, repo in repos.items():
        changes: dict[str, list[str]] = defaultdict(list)
        for item_id, name, current in await repo.list_names():
            category = categorize(name)
            if category != current:
                changes[category].append(item_id)
        for category, item_ids in changes.items():
            count = await repo.set_category(item_ids, category)
            logger.info(
                "category refreshed",
                extra={"kind": kind.value, "category": category, "count": count},
            )
