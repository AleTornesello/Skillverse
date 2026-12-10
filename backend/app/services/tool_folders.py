"""Marks every skill and agent under a tool's own folder (e.g. `.cursor/`) as made for that tool.

Used by migrations, so items indexed before a tool folder was recognised get its tool and model
family without waiting for the next scan.
"""

import logging

from app.models.catalog import ItemKind, ModelFamily, Tool
from app.repositories.items import ItemRepository
from app.services.grouping import regroup

logger = logging.getLogger(__name__)


def folder_pattern(folder: str) -> str:
    """Regex matching a path with `folder` as one of its directories, e.g. `.qoder`."""
    return rf"(^|/){folder.replace('.', r'\.')}/"


async def mark_tool_folders(
    repos: dict[ItemKind, ItemRepository], folders: dict[str, tuple[Tool, ModelFamily]]
) -> None:
    """Set tool and model family on items under each folder, then regroup every repository."""
    for folder, (tool, family) in folders.items():
        for kind, repo in repos.items():
            count = await repo.set_tool_by_path(folder_pattern(folder), tool, family)
            logger.info(
                "items marked", extra={"kind": kind.value, "tool": tool.value, "count": count}
            )
    await regroup(repos, None)
