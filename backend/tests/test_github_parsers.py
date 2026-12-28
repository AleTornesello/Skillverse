import hashlib

import pytest

from app.integrations.github.parsers import (
    Candidate,
    content_hash,
    detect_candidate,
    detect_model_family,
    detect_tool,
    is_workflow_path,
    parse_definition,
    slugify,
    split_frontmatter,
)
from app.models.catalog import UNCATEGORIZED, CatalogItemFields, ItemKind, ModelFamily, Tool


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
        (
            ".github/workflows/daily-triage.md",
            Candidate(ItemKind.WORKFLOW, Tool.GITHUB_AGENTIC_WORKFLOWS),
        ),
        (
            "packages/web/.github/workflows/Docs.MD",
            Candidate(ItemKind.WORKFLOW, Tool.GITHUB_AGENTIC_WORKFLOWS),
        ),
        (".github/workflows/shared/mcp.md", None),
        (".github/workflows/README.md", None),
        (".github/workflows/ci.lock.yml", None),
        (".github/workflows/ci.yml", None),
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
    assert detect_tool(".cursor/reviewer.md") == Tool.CURSOR


def test_agents_md_is_never_a_definition() -> None:
    assert detect_candidate("agents/AGENTS.md") is None
    assert not is_workflow_path(".github/workflows/AGENTS.md")
    assert is_workflow_path(".github/workflows/triage.md")


def test_slugify() -> None:
    assert slugify("  Machine Learning, NLP! ") == "machine-learning-nlp"
    assert slugify("x" * 80) == "x" * 50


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
    assert fields.subcategory == "errors-fixes"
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
    assert fields.subcategory is None


def test_long_values_are_capped() -> None:
    text = f"---\nname: {'n' * 500}\ndescription: {'d' * 5000}\n---\nbody"
    candidate = Candidate(ItemKind.SKILL, Tool.UNKNOWN)

    fields = parse_definition("SKILL.md", text, candidate)

    assert fields is not None
    assert len(fields.name) == 200
    assert len(fields.description) == 2000


def test_content_hash_ignores_frontmatter_and_case_of_name() -> None:
    expected = hashlib.sha256(b"a11y-audit\nBody").hexdigest()
    assert content_hash(" A11y-Audit ", "Body\n") == expected
    assert content_hash("A11y-Audit", "Body\n") == content_hash("a11y-audit", "Body")
    assert content_hash("a11y-audit", "Body") != content_hash("a11y-audit", "Other body")


WORKFLOW_CANDIDATE = Candidate(ItemKind.WORKFLOW, Tool.GITHUB_AGENTIC_WORKFLOWS)

WORKFLOW = """---
description: Triage new issues and label them.
on:
  issues:
    types: [opened]
  schedule:
    - cron: "0 9 * * 1"
  workflow_dispatch:
  stop-after: +30d
  reaction: eyes
permissions:
  contents: read
  issues: read
engine:
  id: claude
  model: claude-sonnet-4
tools:
  github:
    toolsets: [issues]
  web-fetch:
safe-outputs:
  add-labels:
    allowed: [bug]
  add-comment:
  staged: true
  github-token: ${{ secrets.TOKEN }}
labels: [triage, issues]
---

# Issue Triage

Read the issue and add a label.
"""


def test_parse_workflow_reads_triggers_engine_tools_and_outputs() -> None:
    fields = parse_definition(".github/workflows/issue-triage.md", WORKFLOW, WORKFLOW_CANDIDATE)

    assert fields is not None
    assert fields.name == "Issue Triage"
    assert fields.description == "Triage new issues and label them."
    assert fields.tags == ["triage", "issues"]
    assert fields.tool == Tool.GITHUB_AGENTIC_WORKFLOWS
    assert fields.model == "claude-sonnet-4"
    assert fields.model_family == ModelFamily.CLAUDE
    assert fields.frontmatter["on"] == (
        "issues: {types: [opened]}, schedule: [{cron: 0 9 * * 1}], workflow_dispatch, "
        "stop-after: +30d, reaction: eyes"
    )
    assert fields.workflow is not None
    assert fields.workflow.triggers == ["issues", "schedule", "workflow_dispatch"]
    assert fields.workflow.schedules == ["0 9 * * 1"]
    assert fields.workflow.engine == "claude"
    assert fields.workflow.tools == ["github", "web-fetch"]
    assert fields.workflow.safe_outputs == ["add-labels", "add-comment"]
    assert fields.workflow.permissions == {"contents": "read", "issues": "read"}


@pytest.mark.parametrize(
    ("engine", "family"),
    [
        ("", ModelFamily.COPILOT),
        ("engine: copilot\n", ModelFamily.COPILOT),
        ("engine: claude\n", ModelFamily.CLAUDE),
        ("engine: codex\n", ModelFamily.GPT),
        ("engine: gemini\n", ModelFamily.GEMINI),
        ("engine: copilot\nmodel: gpt-5\n", ModelFamily.GPT),
    ],
)
def test_workflow_model_family_follows_its_engine(engine: str, family: ModelFamily) -> None:
    text = f"---\non: issues\n{engine}---\nDo it."

    fields = parse_definition(".github/workflows/x.md", text, WORKFLOW_CANDIDATE)

    assert fields is not None and fields.model_family == family


def test_workflow_shorthand_triggers() -> None:
    daily = parse_definition(
        ".github/workflows/report.md",
        "---\non: daily\npermissions: read-all\n---\nReport.",
        WORKFLOW_CANDIDATE,
    )
    events = parse_definition(
        ".github/workflows/report.md",
        "---\non: [push, pull_request]\n---\nCheck.",
        WORKFLOW_CANDIDATE,
    )

    assert daily is not None and daily.workflow is not None
    assert (daily.workflow.triggers, daily.workflow.schedules) == (["schedule"], ["daily"])
    assert daily.workflow.permissions == {"all": "read-all"}
    assert daily.name == "report"
    assert events is not None and events.workflow is not None
    assert events.workflow.triggers == ["push", "pull_request"]


def test_markdown_without_triggers_is_not_a_workflow() -> None:
    notes = "---\ntitle: Notes\n---\n# Notes"

    assert parse_definition(".github/workflows/notes.md", notes, WORKFLOW_CANDIDATE) is None
    assert parse_definition(".github/workflows/plain.md", "# Plain", WORKFLOW_CANDIDATE) is None


def test_quoted_on_key_is_read_too() -> None:
    frontmatter, _ = split_frontmatter('---\n"on": issues\n---\nx')

    assert frontmatter == {"on": "issues"}


AGENT_CANDIDATE = Candidate(ItemKind.AGENT, Tool.UNKNOWN)


@pytest.mark.parametrize(
    ("path", "name"),
    [
        (".github/agents/planner.agent.md", "planner"),
        ("agents/notes.md", "notes"),
    ],
)
def test_agent_without_a_name_is_named_after_its_file(path: str, name: str) -> None:
    fields = parse_definition(path, "---\ndescription: Plans.\n---\nPlan.", AGENT_CANDIDATE)

    assert fields is not None
    assert fields.name == name


def test_comma_separated_tags_are_split_on_commas_only() -> None:
    text = "---\nname: x\ntags: machine learning, NLP, , nlp\n---\nbody"

    fields = parse_definition("agents/x.md", text, AGENT_CANDIDATE)

    assert fields is not None
    assert fields.tags == ["machine-learning", "nlp"]


def test_agent_model_is_capped() -> None:
    text = f"---\nname: x\nmodel: {'m' * 300}\n---\nbody"

    fields = parse_definition("agents/x.md", text, AGENT_CANDIDATE)

    assert fields is not None
    assert fields.model == "m" * 200


def test_nested_frontmatter_is_flattened_in_flow_style() -> None:
    text = "---\nname: x\nmeta: {a: {b: 1, c: [2, 3]}, d: [4, 5]}\n---\nbody"

    fields = parse_definition("agents/x.md", text, AGENT_CANDIDATE)

    assert fields is not None
    assert fields.frontmatter["meta"] == "a: {b: 1, c: [2, 3]}, d: [4, 5]"


def _workflow(frontmatter: str) -> CatalogItemFields:
    fields = parse_definition(
        ".github/workflows/x.md", f"---\n{frontmatter}\n---\nDo it.", WORKFLOW_CANDIDATE
    )
    assert fields is not None
    assert fields.workflow is not None
    return fields


def test_workflow_schedules_as_a_string_or_a_list_of_strings() -> None:
    single = _workflow('on:\n  schedule: "0 9 * * 1"')
    listed = _workflow('on:\n  schedule: ["0 9 * * 1", {cron: "0 18 * * 5"}]')

    assert single.workflow is not None
    assert single.workflow.schedules == ["0 9 * * 1"]
    assert listed.workflow is not None
    assert listed.workflow.schedules == ["0 9 * * 1", "0 18 * * 5"]


def test_workflow_triggers_and_schedules_are_capped() -> None:
    cron = _workflow(f'on:\n  schedule: "{"1" * 150}"')
    fuzzy = _workflow(f"on: daily {'x' * 150}")
    event = _workflow("on: issues")

    assert cron.workflow is not None
    assert cron.workflow.schedules == ["1" * 100]
    assert fuzzy.workflow is not None
    assert fuzzy.workflow.schedules == [f"daily {'x' * 94}"]
    assert event.workflow is not None
    assert event.workflow.triggers == ["issues"]


def test_workflow_engine_values_are_capped_and_blank_ones_dropped() -> None:
    long_id = _workflow(f"on: issues\nengine: {'e' * 80}")
    mapping = _workflow(f"on: issues\nengine: {{id: {'e' * 80}, model: {'m' * 300}}}")
    blank = _workflow('on: issues\nengine: " "')

    assert long_id.workflow is not None
    assert long_id.workflow.engine == "e" * 50
    assert mapping.workflow is not None
    assert mapping.workflow.engine == "e" * 50
    assert mapping.model == "m" * 200
    assert blank.workflow is not None
    assert blank.workflow.engine is None


def test_workflow_model_is_capped() -> None:
    fields = _workflow(f"on: issues\nmodel: {'m' * 300}")

    assert fields.model == "m" * 200


def test_blank_workflow_permissions_are_ignored() -> None:
    fields = _workflow('on: issues\npermissions: " "')

    assert fields.workflow is not None
    assert fields.workflow.permissions == {}


def test_split_frontmatter_ignores_frontmatter_that_is_not_a_mapping() -> None:
    text = "---\n- a\n- b\n---\nbody"

    assert split_frontmatter(text) == ({}, text)


def test_workflow_with_an_unusable_on_value_has_no_triggers() -> None:
    parsed = parse_definition(
        ".github/workflows/report.md", "---\non: 5\n---\nReport.", WORKFLOW_CANDIDATE
    )

    assert parsed is not None and parsed.workflow is not None
    assert (parsed.workflow.triggers, parsed.workflow.schedules) == ([], [])
