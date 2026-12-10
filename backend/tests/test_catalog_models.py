"""Item models must read documents written before newer fields existed."""

from typing import Any

from app.models.catalog import CatalogItemRead, CatalogItemSummary

# The shape of an item indexed before last activity dates were stored.
LEGACY_ITEM: dict[str, Any] = {
    "id": "6b1a947c0000000000000000",
    "kind": "agent",
    "name": "bug-hunter",
    "description": "Finds bugs.",
    "category": "debugging",
    "tags": [],
    "tool": "claude-code",
    "model_family": "claude",
    "model": None,
    "repo_full_name": "acme/tools",
    "path": ".claude/agents/bug-hunter.md",
    "html_url": "https://github.com/acme/tools/blob/sha/.claude/agents/bug-hunter.md",
    "indexed_at": "2026-12-01T00:00:00Z",
    "model_families": ["claude"],
    "variants": [
        {
            "path": ".claude/agents/bug-hunter.md",
            "html_url": "https://github.com/acme/tools/blob/sha/.claude/agents/bug-hunter.md",
            "tool": "claude-code",
            "model_family": "claude",
            "model": None,
        }
    ],
    "commit_sha": "sha",
    "frontmatter": {},
    "body": "Hunt bugs.",
}


def test_summary_of_item_without_last_activity_reads_as_unknown() -> None:
    item = CatalogItemSummary.model_validate(LEGACY_ITEM)

    assert item.last_activity_at is None
    assert item.variants[0].last_commit_at is None


def test_detail_of_item_without_last_activity_reads_as_unknown() -> None:
    assert CatalogItemRead.model_validate(LEGACY_ITEM).last_activity_at is None
