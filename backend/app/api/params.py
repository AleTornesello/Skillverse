"""Query parameters shared by list endpoints."""

from dataclasses import dataclass
from datetime import datetime
from typing import Annotated

from fastapi import Depends, Query

from app.api.dependencies import CurrentUserDep
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.permissions import Permission
from app.models.catalog import ModelFamily
from app.repositories.items import ItemFilter

MAX_PAGE_SIZE = 100


@dataclass(frozen=True)
class Pagination:
    page: int
    page_size: int


def get_pagination(
    page: Annotated[int, Query(ge=1, description="1-based page number")] = 1,
    page_size: Annotated[int, Query(ge=1, le=MAX_PAGE_SIZE)] = 20,
) -> Pagination:
    return Pagination(page=page, page_size=page_size)


PaginationDep = Annotated[Pagination, Depends(get_pagination)]


def get_item_filter(
    q: Annotated[str | None, Query(max_length=200, description="Full-text search")] = None,
    model_family: ModelFamily | None = None,
    repository: Annotated[
        str | None,
        Query(
            max_length=200,
            pattern=r"^[A-Za-z0-9_.-]+(/[A-Za-z0-9_.-]+)?$",
            description="Only items of this GitHub owner (`acme`) or repository (`acme/tools`)",
        ),
    ] = None,
    updated_after: Annotated[
        datetime | None,
        Query(description="Only items whose files changed on GitHub at or after this time"),
    ] = None,
    updated_before: Annotated[
        datetime | None,
        Query(description="Only items whose files last changed on GitHub before this time"),
    ] = None,
    min_stars: Annotated[
        int | None,
        Query(ge=0, description="Only items of repositories with at least this many stars"),
    ] = None,
) -> ItemFilter:
    """Filters shared by the item lists and the category counts."""
    return ItemFilter(
        q=q or None,
        model_family=model_family,
        repository=repository or None,
        updated_after=updated_after,
        updated_before=updated_before,
        min_stars=min_stars or None,
    )


ItemFilterDep = Annotated[ItemFilter, Depends(get_item_filter)]


def get_favorites_of(
    user: CurrentUserDep,
    favorites: Annotated[
        bool,
        Query(
            description=(
                "Only the signed-in user's favorites. Answers 401 `unauthorized` to anonymous "
                "visitors."
            )
        ),
    ] = False,
) -> str | None:
    """The id of the user whose favorites the list is narrowed to, or None for no narrowing."""
    if not favorites:
        return None
    if user is None:
        raise UnauthorizedError("Sign in to see your favorites")
    if Permission.FAVORITES_MANAGE not in user.permissions:
        raise ForbiddenError("Your account is not allowed to do this")
    return user.id


FavoritesOfDep = Annotated[str | None, Depends(get_favorites_of)]
