"""Local evaluation of the path qualifiers of GitHub code search queries.

Code search finds repositories; the indexer then reads each repository's whole tree. To index
only the files the configured queries are about, each file path is checked here against the
`path:`, `filename:` and `extension:` qualifiers of the queries (a `-` prefix negates one).
Other terms (free text, `language:`, `repo:`...) cannot be checked from a path and are ignored.
"""

import shlex
from dataclasses import dataclass
from fnmatch import fnmatchcase
from pathlib import PurePosixPath

_QUALIFIERS = ("path", "filename", "extension")


@dataclass(frozen=True)
class _Term:
    qualifier: str
    value: str
    negated: bool

    def matches(self, path: str) -> bool:
        return self._test(path) != self.negated

    def _test(self, path: str) -> bool:
        lowered = path.lower()
        name = PurePosixPath(lowered).name
        if self.qualifier == "filename":
            return fnmatchcase(name, self.value) if "*" in self.value else name == self.value
        if self.qualifier == "extension":
            return name.endswith(f".{self.value.lstrip('.')}")
        return _path_matches(lowered, self.value)


def _path_matches(path: str, value: str) -> bool:
    """`path:` semantics: `/x` is anchored at the root, globs match the whole path, and a plain
    value matches when it starts at a path segment (`.claude/agents` matches
    `a/.claude/agents/b.md` but not `my.claude/agents/b.md`)."""
    if "*" in value:
        pattern = value.lstrip("/")
        return fnmatchcase(path, pattern) or fnmatchcase(path, f"*/{pattern}")
    if value.startswith("/"):
        return f"{path}/".startswith(f"{value.strip('/')}/")
    return f"/{value.strip('/')}" in f"/{path}"


@dataclass(frozen=True)
class ScanQuery:
    text: str
    terms: tuple[_Term, ...]

    @classmethod
    def parse(cls, text: str) -> "ScanQuery":
        try:
            tokens = shlex.split(text)
        except ValueError:
            tokens = text.split()
        terms: list[_Term] = []
        for token in tokens:
            negated = token.startswith("-")
            key, sep, value = token.lstrip("-").partition(":")
            if sep and key.lower() in _QUALIFIERS and value:
                terms.append(_Term(key.lower(), value.lower(), negated))
        return cls(text=text, terms=tuple(terms))

    def matches(self, path: str) -> bool:
        return all(term.matches(path) for term in self.terms)


class QueryMatcher:
    """True for a path that matches at least one of the queries."""

    def __init__(self, queries: list[str]) -> None:
        self._queries = [ScanQuery.parse(q) for q in queries]

    def matches(self, path: str) -> bool:
        return any(query.matches(path) for query in self._queries)
