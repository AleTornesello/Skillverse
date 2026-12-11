"""Read side of the catalog, used by the web-facing API."""

from app.core.errors import NotFoundError
from app.models.catalog import (
    CatalogItemRead,
    CatalogItemSummary,
    CategoryRead,
    ItemKind,
    Page,
    RepositoryRead,
)
from app.repositories.items import ItemFilter, ItemRepository, ItemSort
from app.repositories.source_repositories import SourceRepositoryRepository

_ACRONYMS = frozenset({"ai", "api", "cd", "ci", "llm", "qa", "seo", "sql", "ui", "ux"})


def category_display_name(slug: str) -> str:
    words = [w.upper() if w in _ACRONYMS else w for w in slug.split("-") if w]
    if not words:
        return slug
    first = words[0]
    return " ".join([first[:1].upper() + first[1:], *words[1:]])


class CatalogService:
    def __init__(
        self,
        items: dict[ItemKind, ItemRepository],
        repositories: SourceRepositoryRepository,
    ) -> None:
        self._items = items
        self._repositories = repositories

    async def list_categories(
        self, kind: ItemKind, item_filter: ItemFilter, *, page: int, page_size: int
    ) -> Page[CategoryRead]:
        rows, total = await self._items[kind].category_counts(
            item_filter, skip=(page - 1) * page_size, limit=page_size
        )
        categories = [
            CategoryRead(slug=slug, name=category_display_name(slug), count=count)
            for slug, count in rows
        ]
        return Page(items=categories, total=total, page=page, page_size=page_size)

    async def list_items(
        self,
        kind: ItemKind,
        item_filter: ItemFilter,
        *,
        sort: ItemSort,
        page: int,
        page_size: int,
        per_repo: int | None = None,
    ) -> Page[CatalogItemSummary]:
        items, total = await self._items[kind].find(
            item_filter,
            sort=sort,
            skip=(page - 1) * page_size,
            limit=page_size,
            per_repo=per_repo,
        )
        return Page(items=items, total=total, page=page, page_size=page_size)

    async def get_item(self, kind: ItemKind, item_id: str) -> CatalogItemRead:
        item = await self._items[kind].get(item_id)
        if item is None:
            raise NotFoundError(f"{kind.value.capitalize()} '{item_id}' not found")
        return item

    async def get_repository(self, full_name: str) -> RepositoryRead:
        repository = await self._repositories.get(full_name)
        if repository is None:
            raise NotFoundError(f"Repository '{full_name}' not found")
        return repository

    async def list_repository_items(
        self, full_name: str, kind: ItemKind, *, page: int, page_size: int
    ) -> Page[CatalogItemSummary]:
        await self.get_repository(full_name)
        return await self.list_items(
            kind,
            ItemFilter(repo_full_name=full_name),
            sort=ItemSort.CATEGORY,
            page=page,
            page_size=page_size,
        )

    async def category_slugs(self, kind: ItemKind, *, limit: int) -> list[str]:
        """Slugs of the categories that hold at least one item, in alphabetical order."""
        rows, _ = await self._items[kind].category_counts(ItemFilter(), skip=0, limit=limit)
        return [slug for slug, _ in rows]

    async def repository_names(self) -> list[str]:
        """Full names of every indexed repository."""
        return [name for name, _ in await self._repositories.list_stars()]
