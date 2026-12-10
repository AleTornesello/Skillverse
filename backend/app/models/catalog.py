"""Catalog models: indexed skills/agents and the GitHub repositories that contain them."""

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, Field


class ItemKind(StrEnum):
    SKILL = "skill"
    AGENT = "agent"


class Tool(StrEnum):
    """The coding tool an item is written for, inferred from where it lives in the repo."""

    CLAUDE_CODE = "claude-code"
    CODEX = "codex"
    GEMINI_CLI = "gemini-cli"
    GITHUB_COPILOT = "github-copilot"
    CURSOR = "cursor"
    OPENCODE = "opencode"
    WINDSURF = "windsurf"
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
    UNKNOWN = "unknown"


UNCATEGORIZED = "uncategorized"


class ItemSource(BaseModel):
    """Where an item was found. `(repo_full_name, path)` is its unique key."""

    repo_full_name: str
    path: str
    commit_sha: str
    html_url: str


class CatalogItemFields(BaseModel):
    """What the indexer extracts from a skill/agent definition file."""

    name: str
    description: str
    category: str
    tags: list[str]
    tool: Tool
    model_family: ModelFamily
    model: str | None
    frontmatter: dict[str, str]
    body: str


class CatalogItemDocument(CatalogItemFields, ItemSource):
    """Mongo shape of a document in the `skills` / `agents` collections (without `_id`)."""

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
    indexed_at: datetime
    created_at: datetime
    updated_at: datetime


class RepositoryRead(RepositoryFields):
    commit_sha: str
    skills_count: int
    agents_count: int
    indexed_at: datetime


class CategoryRead(BaseModel):
    slug: str
    name: str
    count: int = Field(ge=0)


class Page[T](BaseModel):
    items: list[T]
    total: int
    page: int
    page_size: int
