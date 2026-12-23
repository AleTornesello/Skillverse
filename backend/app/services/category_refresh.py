"""Re-derives the category and sub-category of stored items after the naming rules change."""

import logging
from collections import defaultdict

from app.models.catalog import ItemKind
from app.repositories.items import ItemRepository
from app.services.categories import categorize
from app.services.subcategories import subcategorize

logger = logging.getLogger(__name__)


async def refresh_categories(repos: dict[ItemKind, ItemRepository]) -> None:
    """Recompute every item's category and sub-category from its stored name; only changed items
    are written."""
    for kind, repo in repos.items():
        changes: dict[tuple[str, str | None], list[str]] = defaultdict(list)
        for item_id, name, *current in await repo.list_names():
            category = categorize(name)
            subcategory = subcategorize(category, name)
            if [category, subcategory] != current:
                changes[category, subcategory].append(item_id)
        for (category, subcategory), item_ids in changes.items():
            count = await repo.set_category(item_ids, category, subcategory)
            logger.info(
                "category refreshed",
                extra={
                    "kind": kind.value,
                    "category": category,
                    "subcategory": subcategory,
                    "count": count,
                },
            )
