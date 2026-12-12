"""Platform statistics: what the catalog holds, shown on the public stats page."""

from datetime import datetime

from pydantic import BaseModel, Field

from app.models.catalog import ItemKind, ModelFamily, Tool


class KindStats(BaseModel):
    kind: ItemKind
    # Distinct items (identical copies in one repository count once).
    count: int = Field(ge=0)
    # Categories holding at least one item of this kind (`uncategorized` left out).
    categories: int = Field(ge=0)


class CategoryStats(BaseModel):
    slug: str
    name: str
    # Items of every kind in the category.
    count: int = Field(ge=0)


class ModelFamilyStats(BaseModel):
    model_family: ModelFamily
    # Items targeting the family; an item that targets several counts once for each.
    count: int = Field(ge=0)


class ToolStats(BaseModel):
    tool: Tool
    # Items with a copy written for the tool; an item copied for several counts once for each.
    count: int = Field(ge=0)


class NamedCount(BaseModel):
    name: str
    count: int = Field(ge=0)


class ActivityStats(BaseModel):
    """Items whose files changed on GitHub within each window (items of unknown date never
    count)."""

    last_7_days: int = Field(ge=0)
    last_30_days: int = Field(ge=0)
    last_90_days: int = Field(ge=0)
    last_365_days: int = Field(ge=0)


class RepositoryStats(BaseModel):
    full_name: str
    stars: int = Field(ge=0)
    language: str | None
    skills_count: int = Field(ge=0)
    agents_count: int = Field(ge=0)
    workflows_count: int = Field(default=0, ge=0)


class PlatformStatsRead(BaseModel):
    items_total: int = Field(ge=0)
    repositories_total: int = Field(ge=0)
    # Distinct GitHub users and organizations publishing the indexed repositories.
    owners_total: int = Field(ge=0)
    # Sum of the GitHub stars of the indexed repositories.
    stars_total: int = Field(ge=0)
    kinds: list[KindStats]
    top_categories: list[CategoryStats]
    model_families: list[ModelFamilyStats]
    tools: list[ToolStats]
    # The AI engines agentic workflows run on (`copilot` when they name none).
    workflow_engines: list[NamedCount]
    # Main programming language of the repositories, as GitHub detects it.
    languages: list[NamedCount]
    activity: ActivityStats
    most_starred_repositories: list[RepositoryStats]
    largest_repositories: list[RepositoryStats]
    generated_at: datetime
