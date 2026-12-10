"""Pure functions that recognise skill/agent definition files and extract their fields.

Repository content is untrusted: it is only parsed (YAML with `safe_load`), never executed, and
every extracted string is length-capped.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

import yaml

from app.models.catalog import CatalogItemFields, ItemKind, ModelFamily, Tool
from app.services.categories import categorize

_MAX_NAME = 200
_MAX_DESCRIPTION = 2_000
_MAX_TAGS = 20
_MAX_TAG = 50
_MAX_FRONTMATTER_VALUE = 2_000
_MAX_FRONTMATTER_KEYS = 50

_FRONTMATTER = re.compile(r"\A﻿?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_SLUG_INVALID = re.compile(r"[^a-z0-9]+")

# Tool directory -> tool. Order matters only for readability; keys are unique.
_TOOL_DIRECTORIES: dict[str, Tool] = {
    ".claude": Tool.CLAUDE_CODE,
    ".codex": Tool.CODEX,
    ".gemini": Tool.GEMINI_CLI,
    ".github": Tool.GITHUB_COPILOT,
    ".cursor": Tool.CURSOR,
    ".opencode": Tool.OPENCODE,
    ".qoder": Tool.QODER,
    # Google Antigravity reads `.agent/` (skills, rules, workflows); `antigravity/` and
    # `.antigravity/` are the folders repositories use for it.
    ".agent": Tool.ANTIGRAVITY,
    ".antigravity": Tool.ANTIGRAVITY,
    "antigravity": Tool.ANTIGRAVITY,
    ".windsurf": Tool.WINDSURF,
}

# Model family implied by the tool when the definition does not name a model.
_TOOL_MODEL_FAMILY: dict[Tool, ModelFamily] = {
    Tool.CLAUDE_CODE: ModelFamily.CLAUDE,
    Tool.CODEX: ModelFamily.GPT,
    Tool.GEMINI_CLI: ModelFamily.GEMINI,
}

# Tools whose items always get the tool's own family, whatever model they name.
_TOOL_OWNED_FAMILY: dict[Tool, ModelFamily] = {
    Tool.GITHUB_COPILOT: ModelFamily.COPILOT,
    Tool.CURSOR: ModelFamily.CURSOR,
    Tool.OPENCODE: ModelFamily.OPENCODE,
    Tool.QODER: ModelFamily.QODER,
    Tool.ANTIGRAVITY: ModelFamily.ANTIGRAVITY,
}

# Substrings of a `model:` value -> family. Claude Code aliases (sonnet, opus, haiku) included.
_MODEL_PATTERNS: list[tuple[re.Pattern[str], ModelFamily]] = [
    (re.compile(r"claude|sonnet|opus|haiku|anthropic"), ModelFamily.CLAUDE),
    (re.compile(r"gpt|openai|\bo[134](-|\b)|codex"), ModelFamily.GPT),
    (re.compile(r"gemini|google"), ModelFamily.GEMINI),
    (re.compile(r"deepseek"), ModelFamily.DEEPSEEK),
    (re.compile(r"qwen"), ModelFamily.QWEN),
    (re.compile(r"llama"), ModelFamily.LLAMA),
    (re.compile(r"mistral|mixtral|codestral|devstral"), ModelFamily.MISTRAL),
    (re.compile(r"grok|xai"), ModelFamily.GROK),
]


@dataclass(frozen=True)
class Candidate:
    kind: ItemKind
    tool: Tool


def detect_candidate(path: str) -> Candidate | None:
    """Decide from its path alone whether a file may be a skill or agent definition."""
    pure = PurePosixPath(path)
    if pure.suffix.lower() != ".md":
        return None
    tool = detect_tool(path)
    if pure.name.lower() == "skill.md":
        return Candidate(ItemKind.SKILL, tool)
    if pure.name.lower() in {"readme.md", "agents.md"}:
        return None
    if "agents" in (part.lower() for part in pure.parent.parts):
        return Candidate(ItemKind.AGENT, tool)
    return None


def detect_tool(path: str) -> Tool:
    for part in PurePosixPath(path).parts[:-1]:
        tool = _TOOL_DIRECTORIES.get(part.lower())
        if tool is not None:
            return tool
    return Tool.UNKNOWN


def detect_model_family(model: str | None, tool: Tool) -> ModelFamily:
    # Copilot, Cursor, opencode, Qoder and Antigravity pick the model themselves, so their items
    # belong to the tool even when they name a model.
    tool_owned = _TOOL_OWNED_FAMILY.get(tool)
    if tool_owned is not None:
        return tool_owned
    if model:
        lowered = model.lower()
        for pattern, family in _MODEL_PATTERNS:
            if pattern.search(lowered):
                return family
    # A SKILL.md outside a known tool folder says nothing about its model: many tools read it.
    return _TOOL_MODEL_FAMILY.get(tool, ModelFamily.UNKNOWN)


def slugify(value: str) -> str:
    return _SLUG_INVALID.sub("-", value.lower()).strip("-")[:_MAX_TAG]


def split_frontmatter(text: str) -> tuple[dict[str, Any], str]:
    match = _FRONTMATTER.match(text)
    if match is None:
        return {}, text
    try:
        data = yaml.safe_load(match.group(1))
    except yaml.YAMLError:
        return {}, text
    if not isinstance(data, dict):
        return {}, text
    return {str(k): v for k, v in data.items()}, text[match.end() :]


def _as_text(value: Any, limit: int) -> str | None:
    if value is None or isinstance(value, (dict, list)):
        return None
    text = str(value).strip()
    return text[:limit] if text else None


def _flatten(value: Any) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    if isinstance(value, dict):
        return ", ".join(f"{k}: {v}" for k, v in value.items())
    return str(value)


def _tags(value: Any) -> list[str]:
    raw: list[Any]
    if isinstance(value, str):
        raw = value.split(",")
    elif isinstance(value, list):
        raw = value
    else:
        return []
    tags = [slugify(str(tag)) for tag in raw]
    return list(dict.fromkeys(tag for tag in tags if tag))[:_MAX_TAGS]


def _default_name(path: str, kind: ItemKind) -> str:
    pure = PurePosixPath(path)
    if kind is ItemKind.SKILL:
        return pure.parent.name or pure.stem
    return pure.name.removesuffix(".md").removesuffix(".agent")


def content_hash(name: str, body: str) -> str:
    """Identity of a definition: copies with the same name and body are the same item, even
    when their frontmatter differs between tools (e.g. a `model:` only Claude Code reads)."""
    return hashlib.sha256(f"{name.strip().lower()}\n{body.strip()}".encode()).hexdigest()


def parse_definition(path: str, text: str, candidate: Candidate) -> CatalogItemFields | None:
    """Extract an item from a definition file, or `None` if the file is not a real definition.

    Agents must carry frontmatter with a `name` or `description`, because any Markdown file in
    an `agents/` directory is a candidate. Skills are recognised by their file name alone.
    """
    frontmatter, body = split_frontmatter(text)
    name = _as_text(frontmatter.get("name"), _MAX_NAME)
    description = _as_text(frontmatter.get("description"), _MAX_DESCRIPTION)
    if candidate.kind is ItemKind.AGENT and name is None and description is None:
        return None

    model = _as_text(frontmatter.get("model"), _MAX_NAME)
    flat_frontmatter = {
        key[:_MAX_NAME]: _flatten(value)[:_MAX_FRONTMATTER_VALUE]
        for key, value in list(frontmatter.items())[:_MAX_FRONTMATTER_KEYS]
        if value is not None
    }
    name = name or _default_name(path, candidate.kind)
    return CatalogItemFields(
        name=name,
        description=description or "",
        # From the name alone, so every item lands in the same fixed set of categories whatever
        # its frontmatter says (a `category:` key is kept in `frontmatter` only).
        category=categorize(name),
        tags=_tags(frontmatter.get("tags")),
        tool=candidate.tool,
        model_family=detect_model_family(model, candidate.tool),
        model=model,
        frontmatter=flat_frontmatter,
        body=body.strip(),
    )
