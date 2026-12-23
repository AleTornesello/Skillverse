"""Pure functions that recognise skill/agent/workflow definition files and extract their fields.

Repository content is untrusted: it is only parsed (YAML with `safe_load`), never executed, and
every extracted string is length-capped.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import PurePosixPath
from typing import Any

import yaml

from app.models.catalog import CatalogItemFields, ItemKind, ModelFamily, Tool, WorkflowDetails
from app.services.categories import categorize
from app.services.subcategories import subcategorize

_MAX_NAME = 200
_MAX_DESCRIPTION = 2_000
_MAX_TAGS = 20
_MAX_TAG = 50
_MAX_FRONTMATTER_VALUE = 2_000
_MAX_FRONTMATTER_KEYS = 50
_MAX_WORKFLOW_ENTRIES = 30

_FRONTMATTER = re.compile(r"\A﻿?---[ \t]*\r?\n(.*?)\r?\n---[ \t]*(?:\r?\n|\Z)", re.DOTALL)
_SLUG_INVALID = re.compile(r"[^a-z0-9]+")
_HEADING = re.compile(r"^#[ \t]+(.+?)[ \t#]*$", re.MULTILINE)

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
    # GitHub Copilot is the default engine of an agentic workflow.
    Tool.GITHUB_AGENTIC_WORKFLOWS: ModelFamily.COPILOT,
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


def is_workflow_path(path: str) -> bool:
    """A Markdown file directly in `.github/workflows/`, where GitHub Agentic Workflows live
    (next to the `.lock.yml` compiled from them). Files in subfolders, such as `shared/`, are
    imported by workflows rather than run."""
    parts = [part.lower() for part in PurePosixPath(path).parts]
    return (
        len(parts) >= 3
        and parts[-3:-1] == [".github", "workflows"]
        and parts[-1].endswith(".md")
        and parts[-1] not in {"readme.md", "agents.md"}
    )


def detect_candidate(path: str) -> Candidate | None:
    """Decide from its path alone whether a file may be a skill, agent or workflow."""
    pure = PurePosixPath(path)
    if pure.suffix.lower() != ".md":
        return None
    if is_workflow_path(path):
        return Candidate(ItemKind.WORKFLOW, Tool.GITHUB_AGENTIC_WORKFLOWS)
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
    return {_key(k): v for k, v in data.items()}, text[match.end() :]


def _key(key: Any) -> str:
    # YAML 1.1 reads an unquoted `on:` key (a workflow's triggers) as the boolean `true`.
    return "on" if key is True else str(key)


def _as_text(value: Any, limit: int) -> str | None:
    if value is None or isinstance(value, (dict, list)):
        return None
    text = str(value).strip()
    return text[:limit] if text else None


def _flatten(value: Any) -> str:
    """One line of text for a frontmatter value; nested values in YAML flow style, so
    `on: {issues: {types: [opened]}, workflow_dispatch: null}` reads `issues: {types: [opened]},
    workflow_dispatch`."""
    if isinstance(value, list):
        return ", ".join(_flow(v) for v in value)
    if isinstance(value, dict):
        return ", ".join(_flow_entry(k, v) for k, v in value.items())
    return str(value)


def _flow(value: Any) -> str:
    if isinstance(value, list):
        return f"[{', '.join(_flow(v) for v in value)}]"
    if isinstance(value, dict):
        return f"{{{', '.join(_flow_entry(k, v) for k, v in value.items())}}}"
    return str(value)


def _flow_entry(key: Any, value: Any) -> str:
    # A key without a value (`workflow_dispatch:`) is shown alone rather than as `None`.
    return _key(key) if value is None else f"{_key(key)}: {_flow(value)}"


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


def _default_name(path: str, kind: ItemKind, body: str) -> str:
    pure = PurePosixPath(path)
    if kind is ItemKind.SKILL:
        return pure.parent.name or pure.stem
    if kind is ItemKind.WORKFLOW:
        # A workflow's prompt usually opens with its title.
        heading = _HEADING.search(body)
        if heading is not None:
            return heading.group(1).strip()[:_MAX_NAME]
        return pure.stem
    return pure.name.removesuffix(".md").removesuffix(".agent")


# Keys of `on:` that configure gh-aw itself rather than name an event. Events use underscores
# (`pull_request`); most gh-aw settings use hyphens (`stop-after`) and are skipped by that alone.
_TRIGGER_SETTINGS = frozenset({"reaction", "forks", "roles", "bots", "steps", "if", "needs"})
# Keys of `safe-outputs:` that configure the outputs rather than allow one.
_SAFE_OUTPUT_SETTINGS = frozenset(
    {
        "allowed-domains",
        "allowed-github-references",
        "app",
        "concurrency",
        "env",
        "footer",
        "github-app",
        "github-token",
        "id-token",
        "jobs",
        "max-patch-size",
        "mentions",
        "messages",
        "report-failed-jobs",
        "runs-on",
        "scripts",
        "staged",
        "steps",
        "threat-detection",
        "timeout-minutes",
    }
)
_FUZZY_SCHEDULE = re.compile(r"^(hourly|daily|weekly|monthly|every)\b", re.IGNORECASE)


def _keys(value: Any, skip: frozenset[str] = frozenset()) -> list[str]:
    """Names listed by a mapping's keys or a list of names, length-capped and de-duplicated."""
    raw: list[Any]
    if isinstance(value, dict):
        raw = list(value)
    elif isinstance(value, list):
        raw = [v for v in value if isinstance(v, str)]
    elif isinstance(value, str):
        raw = [value]
    else:
        return []
    names = [str(name).strip()[:_MAX_TAG] for name in raw]
    unique = dict.fromkeys(n for n in names if n and n.lower() not in skip)
    return list(unique)[:_MAX_WORKFLOW_ENTRIES]


def _schedules(value: Any) -> list[str]:
    """Cron or fuzzy expressions of `on.schedule`: a string, or a list of strings/`{cron: ...}`."""
    entries = value if isinstance(value, list) else [value]
    found: list[str] = []
    for entry in entries:
        expression = entry.get("cron") if isinstance(entry, dict) else entry
        text = _as_text(expression, _MAX_TAG * 2)
        if text:
            found.append(text)
    return found[:_MAX_WORKFLOW_ENTRIES]


def _triggers(value: Any) -> tuple[list[str], list[str]]:
    """`(events, schedules)` of a workflow's `on:` value."""
    if isinstance(value, str):
        text = value.strip()
        # `on: daily` is gh-aw's shorthand for a fuzzy schedule.
        if _FUZZY_SCHEDULE.match(text):
            return ["schedule"], [text[: _MAX_TAG * 2]]
        return _keys(text), []
    if isinstance(value, list):
        return _keys(value), []
    if isinstance(value, dict):
        events = [
            name
            for name in _keys(value, _TRIGGER_SETTINGS)
            if re.fullmatch(r"[a-z_]+", name.lower())
        ]
        return events, _schedules(value.get("schedule")) if "schedule" in value else []
    return [], []


def _engine(value: Any) -> tuple[str | None, str | None]:
    """`(engine id, model)` of `engine:`, a string (`claude`) or a mapping with `id`/`model`."""
    if isinstance(value, dict):
        return _as_text(value.get("id"), _MAX_TAG), _as_text(value.get("model"), _MAX_NAME)
    return _as_text(value, _MAX_TAG), None


def _permissions(value: Any) -> dict[str, str]:
    if isinstance(value, str):
        # `read-all` / `write-all`.
        return {"all": value.strip()[:_MAX_TAG]} if value.strip() else {}
    if not isinstance(value, dict):
        return {}
    return {
        str(scope)[:_MAX_TAG]: str(level)[:_MAX_TAG]
        for scope, level in list(value.items())[:_MAX_WORKFLOW_ENTRIES]
        if isinstance(level, str)
    }


def parse_workflow(frontmatter: dict[str, Any]) -> tuple[WorkflowDetails, str | None]:
    """A workflow's details and the model it runs (its `model:`, else its engine's model, else
    the engine id, so the model family follows the engine)."""
    triggers, schedules = _triggers(frontmatter.get("on"))
    engine, engine_model = _engine(frontmatter.get("engine"))
    details = WorkflowDetails(
        triggers=triggers,
        schedules=schedules,
        engine=engine,
        tools=_keys(frontmatter.get("tools")),
        safe_outputs=_keys(frontmatter.get("safe-outputs"), _SAFE_OUTPUT_SETTINGS),
        permissions=_permissions(frontmatter.get("permissions")),
    )
    model = _as_text(frontmatter.get("model"), _MAX_NAME) or engine_model or engine
    return details, model


def content_hash(name: str, body: str) -> str:
    """Identity of a definition: copies with the same name and body are the same item, even
    when their frontmatter differs between tools (e.g. a `model:` only Claude Code reads)."""
    return hashlib.sha256(f"{name.strip().lower()}\n{body.strip()}".encode()).hexdigest()


def parse_definition(path: str, text: str, candidate: Candidate) -> CatalogItemFields | None:
    """Extract an item from a definition file, or `None` if the file is not a real definition.

    Agents must carry frontmatter with a `name` or `description`, because any Markdown file in
    an `agents/` directory is a candidate. Workflows must declare their triggers (`on:`), which
    sets them apart from other Markdown files in `.github/workflows/`. Skills are recognised by
    their file name alone.
    """
    frontmatter, body = split_frontmatter(text)
    name = _as_text(frontmatter.get("name"), _MAX_NAME)
    description = _as_text(frontmatter.get("description"), _MAX_DESCRIPTION)
    if candidate.kind is ItemKind.AGENT and name is None and description is None:
        return None
    if candidate.kind is ItemKind.WORKFLOW and frontmatter.get("on") is None:
        return None

    workflow: WorkflowDetails | None = None
    if candidate.kind is ItemKind.WORKFLOW:
        workflow, model = parse_workflow(frontmatter)
    else:
        model = _as_text(frontmatter.get("model"), _MAX_NAME)
    flat_frontmatter = {
        key[:_MAX_NAME]: _flatten(value)[:_MAX_FRONTMATTER_VALUE]
        for key, value in list(frontmatter.items())[:_MAX_FRONTMATTER_KEYS]
        if value is not None
    }
    name = name or _default_name(path, candidate.kind, body)
    category = categorize(name)
    return CatalogItemFields(
        name=name,
        description=description or "",
        # From the name alone, so every item lands in the same fixed set of categories whatever
        # its frontmatter says (a `category:` key is kept in `frontmatter` only).
        category=category,
        subcategory=subcategorize(category, name),
        # gh-aw workflows name their tags `labels`.
        tags=_tags(frontmatter.get("tags", frontmatter.get("labels"))),
        tool=candidate.tool,
        model_family=detect_model_family(model, candidate.tool),
        model=model,
        frontmatter=flat_frontmatter,
        body=body.strip(),
        workflow=workflow,
    )
