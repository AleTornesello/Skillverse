from datetime import UTC, datetime

from app.models.catalog import CatalogItemDocument, ItemKind, ModelFamily, Tool
from app.services.model_families import refresh_model_families
from app.services.tool_folders import mark_tool_folders
from tests.fakes import FakeItemRepository

NOW = datetime(2026, 12, 1, tzinfo=UTC)


def skill(path: str, tool: Tool, family: ModelFamily) -> CatalogItemDocument:
    return CatalogItemDocument(
        name="pdf",
        description="Read PDFs",
        category="documents",
        tags=[],
        tool=tool,
        model_family=family,
        model=None,
        frontmatter={},
        body="# pdf",
        repo_full_name="acme/tools",
        path=path,
        commit_sha="sha1",
        html_url=f"https://github.com/acme/tools/blob/sha1/{path}",
        content_hash="same",
        indexed_at=NOW,
        created_at=NOW,
        updated_at=NOW,
    )


async def test_marks_items_in_tool_folders_and_regroups() -> None:
    repos = {kind: FakeItemRepository(kind) for kind in ItemKind}
    skills = repos[ItemKind.SKILL]
    await skills.upsert(skill(".claude/skills/pdf/SKILL.md", Tool.CLAUDE_CODE, ModelFamily.CLAUDE))
    await skills.upsert(skill(".qoder/skills/pdf/SKILL.md", Tool.UNKNOWN, ModelFamily.UNKNOWN))

    await mark_tool_folders(repos, {".qoder": (Tool.QODER, ModelFamily.QODER)})

    by_path = {doc.path: doc for doc in skills.documents.values()}
    assert by_path[".qoder/skills/pdf/SKILL.md"].tool is Tool.QODER
    assert by_path[".claude/skills/pdf/SKILL.md"].tool is Tool.CLAUDE_CODE
    primary = by_path[".claude/skills/pdf/SKILL.md"]
    assert primary.model_families == [ModelFamily.CLAUDE, ModelFamily.QODER]


async def test_refresh_drops_the_claude_default_for_skills_outside_tool_folders() -> None:
    repos = {kind: FakeItemRepository(kind) for kind in ItemKind}
    skills = repos[ItemKind.SKILL]
    await skills.upsert(skill(".claude/skills/pdf/SKILL.md", Tool.CLAUDE_CODE, ModelFamily.CLAUDE))
    await skills.upsert(skill("src/cursor/skills/pdf/SKILL.md", Tool.UNKNOWN, ModelFamily.CLAUDE))

    await refresh_model_families(repos)

    by_path = {doc.path: doc for doc in skills.documents.values()}
    assert by_path["src/cursor/skills/pdf/SKILL.md"].model_family is ModelFamily.UNKNOWN
    assert by_path[".claude/skills/pdf/SKILL.md"].model_family is ModelFamily.CLAUDE
    assert by_path[".claude/skills/pdf/SKILL.md"].model_families == [ModelFamily.CLAUDE]
