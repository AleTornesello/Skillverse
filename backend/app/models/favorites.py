"""Favorites: skills, agents and workflows a signed-in user saved."""

from datetime import datetime

from pydantic import BaseModel

from app.models.catalog import CatalogItemSummary, ItemKind


class FavoriteDocument(BaseModel):
    """Mongo shape of a document in the `favorites` collection (without `_id`).

    `(user_id, kind, item_id)` is its unique key.
    """

    user_id: str
    kind: ItemKind
    item_id: str
    created_at: datetime


class FavoriteKey(BaseModel):
    """Which item is a favorite."""

    kind: ItemKind
    item_id: str


class FavoriteKeysRead(BaseModel):
    """Every favorite of the signed-in user, newest first, to mark them in lists."""

    items: list[FavoriteKey]


class FavoriteRead(BaseModel):
    """A favorite with the item it points to."""

    kind: ItemKind
    created_at: datetime
    item: CatalogItemSummary
