"""What each web app page is about, for search engines and link previews.

Social apps (WhatsApp, Telegram, Slack…) build a link preview from the page's HTML without
running JavaScript, so the meta tags of a page must be known on the server. This service turns
a page of the web app into its title and description; `app.api.pages` renders them as HTML.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from app.core.errors import NotFoundError
from app.models.catalog import CatalogItemRead, ItemKind
from app.repositories.items import ItemFilter, ItemSort
from app.services.catalog import CatalogService, category_display_name

SITE_NAME = "Skillverse"
# Keep the home page's title and description in sync with `frontend/index.html`.
SITE_TAGLINE = "Discover AI agents and skills from GitHub"
SITE_DESCRIPTION = (
    "Discover AI agents, skills and agentic workflows published on GitHub: browse by category, "
    "compare models and tools, and install them in one click."
)
# URL segment of each kind in the web app (keep in sync with `PATH_BY_KIND` in the frontend).
KIND_PATHS: dict[ItemKind, str] = {
    ItemKind.AGENT: "agents",
    ItemKind.SKILL: "skills",
    ItemKind.WORKFLOW: "workflows",
}
_KIND_LABELS: dict[ItemKind, tuple[str, str]] = {
    ItemKind.AGENT: ("Agent", "Agents"),
    ItemKind.SKILL: ("Skill", "Skills"),
    ItemKind.WORKFLOW: ("Agentic workflow", "Agentic workflows"),
}
# Where each kind runs, for the description of its listing page.
_KIND_TOOLS: dict[ItemKind, str] = {
    ItemKind.AGENT: "Claude Code, Copilot, Cursor and more",
    ItemKind.SKILL: "Claude Code, Copilot, Cursor and more",
    ItemKind.WORKFLOW: "GitHub Actions, with Copilot, Claude, Codex or Gemini",
}
# Path of the public stats page in the web app (keep in sync with the frontend router).
STATS_PATH = "/stats"
# WhatsApp shows two lines of description and search engines about 160 characters.
_MAX_DESCRIPTION = 160
_SITEMAP_CATEGORIES = 1000
# A sitemap holds at most 50,000 URLs; the rest of the pages stay reachable through links.
_SITEMAP_MAX_URLS = 50_000


@dataclass(frozen=True)
class PageMeta:
    """Title (without the site name, as Open Graph wants it), description and canonical path."""

    title: str
    description: str
    path: str
    og_type: str = "website"


def _plain(text: str) -> str:
    """One line of text, cut at a word boundary to fit a preview."""
    line = re.sub(r"\s+", " ", text).strip()
    if len(line) <= _MAX_DESCRIPTION:
        return line
    cut = line[: _MAX_DESCRIPTION - 1].rsplit(" ", 1)[0].rstrip(" ,.;:")
    return f"{cut}…"


def _count(n: int, singular: str, plural: str) -> str:
    return f"{n} {singular.lower() if n == 1 else plural.lower()}"


def _join(parts: Iterable[str]) -> str:
    """`a`, `a and b`, `a, b and c`."""
    words = list(parts)
    if len(words) <= 1:
        return "".join(words)
    return f"{', '.join(words[:-1])} and {words[-1]}"


class PageMetaService:
    def __init__(self, catalog: CatalogService) -> None:
        self._catalog = catalog

    def home(self) -> PageMeta:
        return PageMeta(title=SITE_TAGLINE, description=SITE_DESCRIPTION, path="/")

    def stats(self) -> PageMeta:
        return PageMeta(
            title="Platform stats",
            description=_plain(
                "How many AI agents, skills and agentic workflows Skillverse indexes from GitHub: "
                "top categories, models, tools, languages and the most starred repositories."
            ),
            path=STATS_PATH,
        )

    def kind(self, kind: ItemKind) -> PageMeta:
        singular, plural = _KIND_LABELS[kind]
        return PageMeta(
            title=f"AI {plural.lower()} by category",
            description=_plain(
                f"Browse open-source AI {plural.lower()} published on GitHub, grouped by "
                f"category. Find the right {singular.lower()} for {_KIND_TOOLS[kind]}."
            ),
            path=f"/{KIND_PATHS[kind]}",
        )

    async def category(self, kind: ItemKind, slug: str) -> PageMeta:
        singular, plural = _KIND_LABELS[kind]
        name = category_display_name(slug)
        page = await self._catalog.list_items(
            kind, ItemFilter(category=slug), sort=ItemSort.NAME, page=1, page_size=1
        )
        found = _count(page.total, singular, plural) if page.total else plural.lower()
        return PageMeta(
            title=f"{name} {plural.lower()}",
            description=_plain(f"Browse {found} for {name} published on GitHub, on Skillverse."),
            path=f"/{KIND_PATHS[kind]}/categories/{slug}",
        )

    async def repository(
        self, full_name: str, kind: ItemKind | None, item_id: str | None
    ) -> PageMeta:
        """The project page, or the one item it shows when the link selects one."""
        repository = await self._catalog.get_repository(full_name)
        path = f"/repositories/{full_name}"
        item = await self._item(full_name, kind, item_id)
        if item is not None:
            singular, _ = _KIND_LABELS[item.kind]
            fallback = f"{singular} {item.name} from {full_name}, on Skillverse."
            return PageMeta(
                title=f"{item.name} · {singular.lower()} in {full_name}",
                description=_plain(item.description or fallback),
                path=f"{path}?kind={item.kind.value}&item={item.id}",
                og_type="article",
            )
        contents = _join(
            _count(count, *_KIND_LABELS[k])
            for k, count in (
                (ItemKind.AGENT, repository.agents_count),
                (ItemKind.SKILL, repository.skills_count),
                (ItemKind.WORKFLOW, repository.workflows_count),
            )
            if count
        )
        summary = f"{contents or 'AI agents and skills'} from {full_name}, on Skillverse."
        description = (
            f"{repository.description.strip()} · {summary}"
            if repository.description and repository.description.strip()
            else summary
        )
        return PageMeta(title=full_name, description=_plain(description), path=path)

    async def _item(
        self, full_name: str, kind: ItemKind | None, item_id: str | None
    ) -> CatalogItemRead | None:
        # Item ids are Mongo ObjectIds; anything else cannot match and is not looked up.
        if not item_id or len(item_id) > 64:
            return None
        for candidate in [kind] if kind else list(ItemKind):
            try:
                item = await self._catalog.get_item(candidate, item_id)
            except NotFoundError:
                continue
            # A link must not borrow an item of another project for its preview.
            if item.repo_full_name == full_name:
                return item
        return None

    async def sitemap_paths(self) -> list[str]:
        """Every page worth indexing: home, kind and category pages, stats and project pages."""
        paths = ["/"]
        for kind, segment in KIND_PATHS.items():
            paths.append(f"/{segment}")
            slugs = await self._catalog.category_slugs(kind, limit=_SITEMAP_CATEGORIES)
            paths.extend(f"/{segment}/categories/{slug}" for slug in slugs)
        paths.append(STATS_PATH)
        names = await self._catalog.repository_names()
        paths.extend(f"/repositories/{name}" for name in sorted(names))
        return paths[:_SITEMAP_MAX_URLS]
