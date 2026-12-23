"""Catalog models: indexed skills/agents and the GitHub repositories that contain them."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class ItemKind(StrEnum):
    SKILL = "skill"
    AGENT = "agent"
    # A GitHub Agentic Workflow: a Markdown file with frontmatter in `.github/workflows/`.
    WORKFLOW = "workflow"


class Tool(StrEnum):
    """The coding tool an item is written for, inferred from where it lives in the repo."""

    CLAUDE_CODE = "claude-code"
    CODEX = "codex"
    GEMINI_CLI = "gemini-cli"
    GITHUB_COPILOT = "github-copilot"
    CURSOR = "cursor"
    OPENCODE = "opencode"
    QODER = "qoder"
    ANTIGRAVITY = "antigravity"
    WINDSURF = "windsurf"
    # GitHub Agentic Workflows (`gh aw`): run in GitHub Actions by the engine they name.
    GITHUB_AGENTIC_WORKFLOWS = "github-agentic-workflows"
    UNKNOWN = "unknown"


class ModelFamily(StrEnum):
    """The AI model family an item targets (from its `model` field or its tool)."""

    CLAUDE = "claude"
    GPT = "gpt"
    GEMINI = "gemini"
    DEEPSEEK = "deepseek"
    QWEN = "qwen"
    LLAMA = "llama"
    MISTRAL = "mistral"
    GROK = "grok"
    # Everything under `.github/`, `.cursor/`, `.opencode/`, `.qoder/` or an Antigravity folder
    # is written for that tool (GitHub Copilot, Cursor, opencode, Qoder, Antigravity), whatever
    # model it names.
    COPILOT = "copilot"
    CURSOR = "cursor"
    OPENCODE = "opencode"
    QODER = "qoder"
    ANTIGRAVITY = "antigravity"
    UNKNOWN = "unknown"


UNCATEGORIZED = "uncategorized"


class ItemSource(BaseModel):
    """Where an item was found. `(repo_full_name, path)` is its unique key."""

    repo_full_name: str
    path: str
    commit_sha: str
    html_url: str


class ItemVariant(BaseModel):
    """One file of an item. Identical definitions found in several folders of a repository
    (e.g. `.claude/skills/x` and `.cursor/skills/x`) are shown as one item with many variants."""

    path: str
    html_url: str
    tool: Tool
    model_family: ModelFamily
    model: str | None
    # When the last commit touching this file was made; `None` until the scan has fetched it.
    last_commit_at: datetime | None = None


class ItemGrouping(BaseModel):
    """How a stored item relates to its identical copies in the same repository."""

    # Only the primary copy of a group is listed; the other copies are kept for refreshes.
    is_primary: bool = True
    # Every copy of the item (primary first); empty on non-primary copies.
    variants: list[ItemVariant] = Field(default_factory=list)
    # Model families the item targets across its copies (`unknown` only if none is known).
    model_families: list[ModelFamily] = Field(default_factory=list)
    # The most recent `last_commit_at` among the copies: an item is as fresh as its newest copy.
    # `None` while no copy's date is known.
    last_activity_at: datetime | None = None


class WorkflowDetails(BaseModel):
    """How a GitHub Agentic Workflow runs, read from its frontmatter."""

    # Events from `on:` (`issues`, `pull_request`, `schedule`, `slash_command`...).
    triggers: list[str] = Field(default_factory=list)
    # Cron expressions or fuzzy schedules (`daily`, `weekly on monday`) of a scheduled workflow.
    schedules: list[str] = Field(default_factory=list)
    # The AI engine that runs it (`copilot`, `claude`, `codex`, `gemini`, `custom`); `None` when
    # unset, which means GitHub Copilot.
    engine: str | None = None
    # Tools the agent may use (`github`, `bash`, `edit`, `web-fetch`, MCP servers...).
    tools: list[str] = Field(default_factory=list)
    # What it may write back to GitHub through safe outputs (`create-issue`, `add-comment`...).
    safe_outputs: list[str] = Field(default_factory=list)
    # GitHub token permissions, scope -> `read` / `write` / `none` (`all` for `read-all`...).
    permissions: dict[str, str] = Field(default_factory=dict)


class CatalogItemFields(BaseModel):
    """What the indexer extracts from a skill/agent/workflow definition file."""

    name: str
    description: str
    category: str
    # Slug within the category; `None` in categories that are not divided.
    subcategory: str | None = None
    tags: list[str]
    tool: Tool
    model_family: ModelFamily
    model: str | None
    frontmatter: dict[str, str]
    body: str
    # Only on agentic workflows.
    workflow: WorkflowDetails | None = None


class CatalogItemDocument(ItemGrouping, CatalogItemFields, ItemSource):
    """Mongo shape of a document in the `skills` / `agents` collections (without `_id`)."""

    # Identifies identical copies of a definition within a repository (name and body).
    content_hash: str
    # Git object id of the file at `commit_sha`: when it is unchanged on a rescan, the file's
    # `last_commit_at` is kept instead of being fetched again. `None` on items indexed before.
    blob_sha: str | None = None
    last_commit_at: datetime | None = None
    # GitHub stars of the repository, copied here so lists can filter on them. 0 until set.
    repo_stars: int = 0
    indexed_at: datetime
    created_at: datetime
    updated_at: datetime


class CatalogItemSummary(BaseModel):
    id: str
    kind: ItemKind
    name: str
    description: str
    category: str
    tags: list[str]
    tool: Tool
    model_family: ModelFamily
    model: str | None
    repo_full_name: str
    path: str
    html_url: str
    indexed_at: datetime
    # When the item's files were last changed on GitHub (most recent of its copies). Missing on
    # items indexed before it was stored, until a scan backfills it.
    last_activity_at: datetime | None = None
    model_families: list[ModelFamily]
    variants: list[ItemVariant]
    # Only on agentic workflows: their triggers, engine, tools and permissions.
    workflow: WorkflowDetails | None = None


class CatalogItemRead(CatalogItemSummary):
    """Full item, including the definition text."""

    commit_sha: str
    frontmatter: dict[str, str]
    body: str


class RepositoryFields(BaseModel):
    full_name: str
    owner: str
    name: str
    description: str | None
    html_url: str
    default_branch: str
    stars: int
    language: str | None
    topics: list[str]


class RepositoryDocument(RepositoryFields):
    """Mongo shape of a document in the `repositories` collection (without `_id`)."""

    commit_sha: str
    # The scan queries the repository was last indexed with: a change re-indexes it even when
    # its commit is the same. Missing on documents written before it existed (re-indexed).
    scan_queries: list[str] = Field(default_factory=list)
    skills_count: int
    agents_count: int
    # Missing on documents written before workflows were indexed (set by migration 0008).
    workflows_count: int = 0
    indexed_at: datetime
    created_at: datetime
    updated_at: datetime


class RepositoryRead(RepositoryFields):
    commit_sha: str
    skills_count: int
    agents_count: int
    workflows_count: int = 0
    indexed_at: datetime


class SubcategoryRead(BaseModel):
    slug: str
    name: str
    count: int = Field(ge=0)


class CategoryRead(BaseModel):
    slug: str
    name: str
    count: int = Field(ge=0)
    # Largest first, with `general` (items that fit no other one) last. Empty when the category
    # is not divided.
    subcategories: list[SubcategoryRead]


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
