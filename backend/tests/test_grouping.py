from datetime import UTC, datetime

from app.models.catalog import ItemVariant, ModelFamily, Tool
from app.repositories.items import StoredVariant
from app.services.grouping import compute_grouping


def stored(
    item_id: str,
    path: str,
    tool: Tool,
    family: ModelFamily = ModelFamily.UNKNOWN,
    *,
    repo: str = "acme/tools",
    content: str = "h1",
    last_commit_at: datetime | None = None,
) -> StoredVariant:
    return StoredVariant(
        item_id=item_id,
        repo_full_name=repo,
        content_hash=content,
        variant=ItemVariant(
            path=path,
            html_url=f"https://x/{path}",
            tool=tool,
            model_family=family,
            model=None,
            last_commit_at=last_commit_at,
        ),
    )


def test_identical_copies_become_one_item_with_all_variants() -> None:
    grouping = compute_grouping(
        [
            stored("cursor", ".cursor/skills/a11y-audit/SKILL.md", Tool.CURSOR),
            stored("opencode", ".opencode/skills/a11y-audit/SKILL.md", Tool.OPENCODE),
            stored(
                "claude", ".claude/skills/a11y-audit/SKILL.md", Tool.CLAUDE_CODE, ModelFamily.CLAUDE
            ),
        ]
    )

    primary = grouping["claude"]
    assert primary.is_primary
    assert [v.tool for v in primary.variants] == [Tool.CLAUDE_CODE, Tool.CURSOR, Tool.OPENCODE]
    # `unknown` is dropped as soon as one copy names a model family.
    assert primary.model_families == [ModelFamily.CLAUDE]
    assert not grouping["cursor"].is_primary
    assert grouping["cursor"].variants == []
    assert grouping["opencode"].model_families == [ModelFamily.CLAUDE]


def test_different_content_or_repository_is_not_merged() -> None:
    grouping = compute_grouping(
        [
            stored("a", ".claude/skills/x/SKILL.md", Tool.CLAUDE_CODE, content="h1"),
            stored("b", ".cursor/skills/x/SKILL.md", Tool.CURSOR, content="h2"),
            stored("c", ".claude/skills/x/SKILL.md", Tool.CLAUDE_CODE, repo="other/repo"),
        ]
    )

    assert all(group.is_primary for group in grouping.values())
    assert all(len(group.variants) == 1 for group in grouping.values())


def test_item_without_known_model_keeps_unknown() -> None:
    grouping = compute_grouping([stored("a", "agents/x.md", Tool.UNKNOWN)])

    assert grouping["a"].model_families == [ModelFamily.UNKNOWN]


def test_several_families_are_kept_in_order() -> None:
    grouping = compute_grouping(
        [
            stored("a", ".claude/agents/x.md", Tool.CLAUDE_CODE, ModelFamily.CLAUDE),
            stored("b", ".codex/agents/x.md", Tool.CODEX, ModelFamily.GPT),
        ]
    )

    assert grouping["a"].model_families == [ModelFamily.CLAUDE, ModelFamily.GPT]


def test_last_activity_is_the_newest_copy_date() -> None:
    old, new = datetime(2025, 1, 1, tzinfo=UTC), datetime(2026, 9, 1, tzinfo=UTC)
    grouping = compute_grouping(
        [
            stored("claude", ".claude/skills/x/SKILL.md", Tool.CLAUDE_CODE, last_commit_at=old),
            stored("cursor", ".cursor/skills/x/SKILL.md", Tool.CURSOR, last_commit_at=new),
            stored("codex", ".codex/skills/x/SKILL.md", Tool.CODEX),
        ]
    )

    assert grouping["claude"].last_activity_at == new
    assert grouping["cursor"].last_activity_at == new


def test_last_activity_is_unknown_without_any_date() -> None:
    grouping = compute_grouping([stored("a", "agents/x.md", Tool.UNKNOWN)])

    assert grouping["a"].last_activity_at is None
