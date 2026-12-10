import pytest

from app.integrations.github.parsers import (
    Candidate,
    detect_candidate,
    detect_model_family,
    detect_tool,
    parse_definition,
    split_frontmatter,
)
from app.models.catalog import UNCATEGORIZED, ItemKind, ModelFamily, Tool


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("SKILL.md", Candidate(ItemKind.SKILL, Tool.UNKNOWN)),
        ("skills/pdf/SKILL.md", Candidate(ItemKind.SKILL, Tool.UNKNOWN)),
        (".claude/skills/pdf/SKILL.md", Candidate(ItemKind.SKILL, Tool.CLAUDE_CODE)),
        (".claude/agents/reviewer.md", Candidate(ItemKind.AGENT, Tool.CLAUDE_CODE)),
        (".github/agents/planner.agent.md", Candidate(ItemKind.AGENT, Tool.GITHUB_COPILOT)),
        ("agents/qa/tester.md", Candidate(ItemKind.AGENT, Tool.UNKNOWN)),
        (
            "antigravity/agents/change-expectation-agent.md",
            Candidate(ItemKind.AGENT, Tool.ANTIGRAVITY),
        ),
        (".agent/skills/pdf/SKILL.md", Candidate(ItemKind.SKILL, Tool.ANTIGRAVITY)),
        (".claude/agents/README.md", None),
        ("AGENTS.md", None),
        ("docs/guide.md", None),
        (".claude/agents/script.py", None),
    ],
)
def test_detect_candidate(path: str, expected: Candidate | None) -> None:
    assert detect_candidate(path) == expected


def test_detect_tool_ignores_file_name() -> None:
    assert detect_tool(".codex") == Tool.UNKNOWN
    assert detect_tool("x/.gemini/agents/a.md") == Tool.GEMINI_CLI
    assert detect_tool(".qoder/agents/reviewer.md") == Tool.QODER
    assert detect_tool("x/.antigravity/skills/a/SKILL.md") == Tool.ANTIGRAVITY
    assert detect_tool(".agents/skills/a/SKILL.md") == Tool.UNKNOWN


@pytest.mark.parametrize(
    ("model", "tool", "expected"),
    [
        ("sonnet", Tool.UNKNOWN, ModelFamily.CLAUDE),
        ("claude-opus-4", Tool.UNKNOWN, ModelFamily.CLAUDE),
        ("gpt-4.1", Tool.GITHUB_COPILOT, ModelFamily.COPILOT),
        ("o3-mini", Tool.UNKNOWN, ModelFamily.GPT),
        ("deepseek-chat", Tool.UNKNOWN, ModelFamily.DEEPSEEK),
        ("Qwen3-Coder", Tool.UNKNOWN, ModelFamily.QWEN),
        ("inherit", Tool.CLAUDE_CODE, ModelFamily.CLAUDE),
        (None, Tool.CODEX, ModelFamily.GPT),
        (None, Tool.UNKNOWN, ModelFamily.UNKNOWN),
        (None, Tool.GITHUB_COPILOT, ModelFamily.COPILOT),
        (None, Tool.CURSOR, ModelFamily.CURSOR),
        ("anthropic/claude-sonnet-4", Tool.OPENCODE, ModelFamily.OPENCODE),
        ("qwen3-coder", Tool.QODER, ModelFamily.QODER),
        ("gemini-3-pro", Tool.ANTIGRAVITY, ModelFamily.ANTIGRAVITY),
        ("claude-4-sonnet", Tool.CURSOR, ModelFamily.CURSOR),
        ("something-else", Tool.UNKNOWN, ModelFamily.UNKNOWN),
    ],
)
def test_detect_model_family(model: str | None, tool: Tool, expected: ModelFamily) -> None:
    assert detect_model_family(model, tool) == expected


def test_split_frontmatter() -> None:
    frontmatter, body = split_frontmatter("---\nname: x\n---\n# Body\n")

    assert frontmatter == {"name": "x"}
    assert body == "# Body\n"


def test_split_frontmatter_without_frontmatter_returns_text() -> None:
    assert split_frontmatter("# Just text") == ({}, "# Just text")


def test_split_frontmatter_never_constructs_python_objects() -> None:
    text = "---\nname: !!python/object/apply:os.system ['echo hi']\n---\nbody"

    assert split_frontmatter(text) == ({}, text)


AGENT = """---
name: bug-hunter
description: Finds bugs in pull requests.
model: sonnet
category: Bug Hunting
tags: [Review, security, review]
tools: [Read, Grep]
---

You are a meticulous reviewer.
"""


def test_parse_agent_definition() -> None:
    candidate = Candidate(ItemKind.AGENT, Tool.CLAUDE_CODE)

    fields = parse_definition(".claude/agents/bug-hunter.md", AGENT, candidate)

    assert fields is not None
    assert fields.name == "bug-hunter"
    assert fields.description == "Finds bugs in pull requests."
    # From the name, not from the `category:` frontmatter key.
    assert fields.category == "debugging"
    assert fields.frontmatter["category"] == "Bug Hunting"
    assert fields.tags == ["review", "security"]
    assert fields.model == "sonnet"
    assert fields.model_family == ModelFamily.CLAUDE
    assert fields.tool == Tool.CLAUDE_CODE
    assert fields.frontmatter["tools"] == "Read, Grep"
    assert fields.body == "You are a meticulous reviewer."


def test_agent_without_frontmatter_is_ignored() -> None:
    candidate = Candidate(ItemKind.AGENT, Tool.UNKNOWN)

    assert parse_definition("agents/notes.md", "# Notes", candidate) is None


def test_skill_without_frontmatter_uses_directory_name() -> None:
    candidate = Candidate(ItemKind.SKILL, Tool.UNKNOWN)

    fields = parse_definition("skills/pdf-tools/SKILL.md", "Use this to edit PDFs.", candidate)

    assert fields is not None
    assert fields.name == "pdf-tools"
    assert fields.category == "productivity"
    assert fields.description == ""
    assert fields.model_family == ModelFamily.UNKNOWN


def test_unclear_name_is_uncategorized() -> None:
    candidate = Candidate(ItemKind.AGENT, Tool.UNKNOWN)
    text = "---\nname: atlas\ncategory: Testing\n---\nbody"

    fields = parse_definition("agents/atlas.md", text, candidate)

    assert fields is not None
    assert fields.category == UNCATEGORIZED


def test_long_values_are_capped() -> None:
    text = f"---\nname: {'n' * 500}\ndescription: {'d' * 5000}\n---\nbody"
    candidate = Candidate(ItemKind.SKILL, Tool.UNKNOWN)

    fields = parse_definition("SKILL.md", text, candidate)

    assert fields is not None
    assert len(fields.name) == 200
    assert len(fields.description) == 2000


def test_content_hash_ignores_frontmatter_and_case_of_name() -> None:
    from app.integrations.github.parsers import content_hash

    assert content_hash("A11y-Audit", "Body\n") == content_hash("a11y-audit", "Body")
    assert content_hash("a11y-audit", "Body") != content_hash("a11y-audit", "Other body")
