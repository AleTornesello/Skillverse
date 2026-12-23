"""Read side of the catalog, used by the web-facing API."""

from dataclasses import replace

from app.core.errors import NotFoundError
from app.models.catalog import (
    CatalogItemRead,
    CatalogItemSummary,
    CategoryRead,
    ItemKind,
    Page,
    RepositoryRead,
    SubcategoryRead,
)
from app.repositories.favorites import FavoriteRepository
from app.repositories.items import CategoryCount, ItemFilter, ItemRepository, ItemSort
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.subcategories import GENERAL, subcategory_display_name

_ACRONYMS = frozenset({"ai", "api", "cd", "ci", "llm", "qa", "seo", "sql", "ui", "ux"})


def category_display_name(slug: str) -> str:
    words = [w.upper() if w in _ACRONYMS else w for w in slug.split("-") if w]
    if not words:
        return slug
    first = words[0]
    return " ".join([first[:1].upper() + first[1:], *words[1:]])


def _category_read(category: CategoryCount) -> CategoryRead:
    # Largest first, then by slug; `general` is a leftover, so it always closes the list.
    ranked = sorted(
        category.subcategories.items(), key=lambda row: (row[0] == GENERAL, -row[1], row[0])
    )
    return CategoryRead(
        slug=category.slug,
        name=category_display_name(category.slug),
        count=category.count,
        subcategories=[
            SubcategoryRead(
                slug=slug, name=subcategory_display_name(category.slug, slug), count=count
            )
            for slug, count in ranked
        ],
    )


class CatalogService:
    def __init__(
        self,
        items: dict[ItemKind, ItemRepository],
        repositories: SourceRepositoryRepository,
        favorites: FavoriteRepository | None = None,
    ) -> None:
        self._items = items
        self._repositories = repositories
        self._favorites = favorites

    async def _scoped(
        self, kind: ItemKind, item_filter: ItemFilter, favorites_of: str | None
    ) -> ItemFilter:
        """The filter, narrowed to the favorites of user `favorites_of` when set."""
        if favorites_of is None:
            return item_filter
        if self._favorites is None:
            raise RuntimeError("CatalogService needs a FavoriteRepository to filter favorites")
        ids = await self._favorites.item_ids(favorites_of, kind)
        return replace(item_filter, item_ids=tuple(ids))

    async def list_categories(
        self,
        kind: ItemKind,
        item_filter: ItemFilter,
        *,
        page: int,
        page_size: int,
        favorites_of: str | None = None,
    ) -> Page[CategoryRead]:
        """Categories with matching items; with `favorites_of` (a user id), only that user's
        favorites count."""
        rows, total = await self._items[kind].category_counts(
            await self._scoped(kind, item_filter, favorites_of),
            skip=(page - 1) * page_size,
            limit=page_size,
        )
        return Page(
            items=[_category_read(row) for row in rows], total=total, page=page, page_size=page_size
        )

    async def list_items(
        self,
        kind: ItemKind,
        item_filter: ItemFilter,
        *,
        sort: ItemSort,
        page: int,
        page_size: int,
        per_repo: int | None = None,
        favorites_of: str | None = None,
    ) -> Page[CatalogItemSummary]:
        """One page of items; with `favorites_of` (a user id), only that user's favorites."""
        items, total = await self._items[kind].find(
            await self._scoped(kind, item_filter, favorites_of),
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
        return [row.slug for row in rows]

    async def repository_names(self) -> list[str]:
        """Full names of every indexed repository."""
        return [name for name, _ in await self._repositories.list_stars()]
