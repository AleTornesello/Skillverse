import pytest

from app.integrations.github.query import QueryMatcher, ScanQuery


@pytest.mark.parametrize(
    ("query", "path", "expected"),
    [
        ("path:.claude/agents", ".claude/agents/reviewer.md", True),
        ("path:.claude/agents", "plugins/x/.claude/agents/reviewer.md", True),
        ("path:.claude/agents", "agents/reviewer.md", False),
        ("path:.claude/agents", "skills/pdf/SKILL.md", False),
        ("path:.claude/agents", "my.claude/agents/reviewer.md", False),
        ("path:/.claude/agents", "plugins/x/.claude/agents/reviewer.md", False),
        ("path:/.claude/agents", ".claude/agents/reviewer.md", True),
        ("path:**/agents/*.md", "a/b/agents/x.md", True),
        ("filename:SKILL.md", "skills/pdf/SKILL.md", True),
        ("filename:SKILL.md", "skills/pdf/skill.md", True),
        ("filename:SKILL.md", ".claude/agents/reviewer.md", False),
        ("path:.claude filename:SKILL.md", ".claude/skills/pdf/SKILL.md", True),
        ("path:.claude filename:SKILL.md", "skills/pdf/SKILL.md", False),
        ("path:agents -path:.github", ".github/agents/a.md", False),
        ("path:agents -path:.github", ".claude/agents/a.md", True),
        ("path:agents extension:md", "agents/a.md", True),
        ("path:agents extension:md", "agents/a.py", False),
        ('path:"my agents"', "my agents/a.md", True),
        ("code review language:Markdown", "anything/at/all.md", True),
    ],
)
def test_scan_query_matches_paths(query: str, path: str, expected: bool) -> None:
    assert ScanQuery.parse(query).matches(path) is expected


def test_matcher_accepts_a_path_matching_any_query() -> None:
    matcher = QueryMatcher(["path:.claude/agents", "filename:SKILL.md"])

    assert matcher.matches(".claude/agents/a.md")
    assert matcher.matches("skills/pdf/SKILL.md")
    assert not matcher.matches("agents/a.md")


@pytest.mark.parametrize(
    ("query", "path", "expected"),
    [
        # `filename:` looks at the file name only, never at folder names.
        ("filename:SKILL.md", "skill.md/notes.md", False),
        ("filename:*.agent.md", ".github/agents/planner.agent.md", True),
        ("filename:*.agent.md", "x.agent.md/notes.md", False),
        ("extension:.md", "agents/a.md", True),
        # A glob without a leading `*` also matches deeper in the tree.
        ("path:agents/*.md", "plugins/agents/a.md", True),
        ("path:/agents/*.md", "agents/a.md", True),
        ("path:agents/", "docs/agents", True),
        # Only the first `:` separates the qualifier from its value.
        ("path:c:d", "a/b.md", False),
    ],
)
def test_scan_query_qualifier_details(query: str, path: str, expected: bool) -> None:
    assert ScanQuery.parse(query).matches(path) is expected


def test_unbalanced_quotes_fall_back_to_splitting_on_spaces() -> None:
    query = ScanQuery.parse('filename:SKILL.md "unclosed')

    assert query.text == 'filename:SKILL.md "unclosed'
    assert query.matches("skills/pdf/SKILL.md")
    assert not query.matches("skills/pdf/README.md")
