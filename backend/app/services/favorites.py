"""Favorites: skills, agents and workflows a signed-in user saved to find again."""

from collections.abc import Callable
from datetime import UTC, datetime

from app.core.errors import FavoritesLimitError, NotFoundError
from app.models.catalog import CatalogItemSummary, ItemKind, Page
from app.models.favorites import FavoriteDocument, FavoriteKey, FavoriteKeysRead, FavoriteRead
from app.repositories.favorites import FavoriteRepository
from app.repositories.items import ItemRepository

# Most favorites one user may keep. Bounds the favorites filter and the lists, which load all of
# a user's favorites at once.
MAX_FAVORITES = 1000


def _utcnow() -> datetime:
    return datetime.now(UTC)


class FavoriteService:
    def __init__(
        self,
        favorites: FavoriteRepository,
        items: dict[ItemKind, ItemRepository],
        *,
        max_favorites: int = MAX_FAVORITES,
        now: Callable[[], datetime] = _utcnow,
    ) -> None:
        self._favorites = favorites
        self._items = items
        self._max_favorites = max_favorites
        self._now = now

    async def add(self, user_id: str, kind: ItemKind, item_id: str) -> None:
        """Save an item as a favorite. Saving one that is already a favorite changes nothing."""
        if await self._items[kind].get(item_id) is None:
            raise NotFoundError(f"{kind.value.capitalize()} '{item_id}' not found")
        if item_id in await self._favorites.item_ids(user_id, kind):
            return
        if await self._favorites.count(user_id) >= self._max_favorites:
            raise FavoritesLimitError(
                f"You can keep up to {self._max_favorites} favorites. Remove some to add more."
            )
        await self._favorites.add(
            FavoriteDocument(user_id=user_id, kind=kind, item_id=item_id, created_at=self._now())
        )

    async def remove(self, user_id: str, kind: ItemKind, item_id: str) -> None:
        """Remove a favorite. Removing one that isn't a favorite changes nothing."""
        await self._favorites.remove(user_id, kind, item_id)

    async def keys(self, user_id: str) -> FavoriteKeysRead:
        favorites = await self._favorites.list_for_user(user_id)
        return FavoriteKeysRead(
            items=[FavoriteKey(kind=fav.kind, item_id=fav.item_id) for fav in favorites]
        )

    async def list_favorites(
        self, user_id: str, kind: ItemKind | None, *, page: int, page_size: int
    ) -> Page[FavoriteRead]:
        """A user's favorites, newest first, with their items.

        Favorites whose item is no longer indexed (deleted from its repository) are left out.
        """
        favorites = await self._favorites.list_for_user(user_id, kind)
        found: dict[ItemKind, dict[str, CatalogItemSummary]] = {}
        for item_kind in {fav.kind for fav in favorites}:
            ids = [fav.item_id for fav in favorites if fav.kind is item_kind]
            found[item_kind] = await self._items[item_kind].get_many(ids)
        rows = [
            FavoriteRead(kind=fav.kind, created_at=fav.created_at, item=item)
            for fav in favorites
            if (item := found[fav.kind].get(fav.item_id)) is not None
        ]
        start = (page - 1) * page_size
        return Page(
            items=rows[start : start + page_size], total=len(rows), page=page, page_size=page_size
        )
