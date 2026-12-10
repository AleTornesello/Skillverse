"""Groups identical copies of a skill or agent within a repository into one catalog item.

The same definition is often committed once per tool (`.claude/skills/x/SKILL.md`,
`.cursor/skills/x/SKILL.md`, ...). Copies with the same content hash in the same repository
form one item: its primary copy is listed, and carries every copy as a variant.
"""

from collections import defaultdict
from datetime import datetime

from app.models.catalog import ItemGrouping, ItemKind, ModelFamily, Tool
from app.repositories.items import ItemRepository, StoredVariant

_TOOL_RANK = {tool: rank for rank, tool in enumerate(Tool)}


def _rank(stored: StoredVariant) -> tuple[int, str]:
    # Prefer a copy with a known tool (in Tool declaration order), then the shortest path.
    return _TOOL_RANK[stored.variant.tool], f"{len(stored.variant.path):05d}{stored.variant.path}"


def _model_families(group: list[StoredVariant]) -> list[ModelFamily]:
    families = list(dict.fromkeys(stored.variant.model_family for stored in group))
    known: list[ModelFamily] = [f for f in families if f is not ModelFamily.UNKNOWN]
    return known or [ModelFamily.UNKNOWN]


def _last_activity(group: list[StoredVariant]) -> datetime | None:
    dates = [s.variant.last_commit_at for s in group if s.variant.last_commit_at is not None]
    return max(dates, default=None)


def compute_grouping(stored: list[StoredVariant]) -> dict[str, ItemGrouping]:
    """Per item id: whether it is its group's primary copy, and the group's variants."""
    groups: dict[tuple[str, str], list[StoredVariant]] = defaultdict(list)
    for item in stored:
        groups[(item.repo_full_name, item.content_hash)].append(item)

    result: dict[str, ItemGrouping] = {}
    for members in groups.values():
        members.sort(key=_rank)
        families = _model_families(members)
        last_activity = _last_activity(members)
        primary, *copies = members
        result[primary.item_id] = ItemGrouping(
            is_primary=True,
            variants=[member.variant for member in members],
            model_families=families,
            last_activity_at=last_activity,
        )
        for copy in copies:
            result[copy.item_id] = ItemGrouping(
                is_primary=False, model_families=families, last_activity_at=last_activity
            )
    return result


async def regroup(items: dict[ItemKind, ItemRepository], repo_full_name: str | None) -> None:
    """Recompute the groups of one repository, or of every repository when `None`."""
    for repository in items.values():
        stored = await repository.list_variants(repo_full_name)
        await repository.apply_grouping(compute_grouping(stored))
