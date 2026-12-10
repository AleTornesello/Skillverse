"""Re-derives the model family of stored items after the detection rules change."""

import logging
from collections import defaultdict

from app.integrations.github.parsers import detect_model_family
from app.models.catalog import ItemKind, ModelFamily
from app.repositories.items import ItemRepository
from app.services.grouping import regroup

logger = logging.getLogger(__name__)


async def refresh_model_families(repos: dict[ItemKind, ItemRepository]) -> None:
    """Recompute every item's family from its stored `model` and `tool`, then regroup."""
    for kind, repo in repos.items():
        changes: dict[ModelFamily, list[str]] = defaultdict(list)
        for stored in await repo.list_variants():
            family = detect_model_family(stored.variant.model, stored.variant.tool)
            if family is not stored.variant.model_family:
                changes[family].append(stored.item_id)
        for family, item_ids in changes.items():
            count = await repo.set_model_family(item_ids, family)
            logger.info(
                "model family refreshed",
                extra={"kind": kind.value, "family": family.value, "count": count},
            )
    await regroup(repos, None)
