"""The signed-in user's favorite skills, agents and workflows. Every endpoint needs sign-in."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.api.dependencies import FavoriteServiceDep, RequiredUserDep, require_permission
from app.api.params import PaginationDep
from app.core.permissions import Permission
from app.models.catalog import ItemKind, Page
from app.models.errors import ErrorResponse
from app.models.favorites import FavoriteKeysRead, FavoriteRead

router = APIRouter(
    prefix="/favorites",
    tags=["favorites"],
    dependencies=[Depends(require_permission(Permission.FAVORITES_MANAGE))],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
    },
)


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get(
    "",
    response_model=Page[FavoriteRead],
    summary="List the signed-in user's favorites, newest first, with their items",
    description="Favorites whose item is no longer indexed are left out.",
    operation_id="list_favorites",
)
async def list_favorites(
    user: RequiredUserDep,
    service: FavoriteServiceDep,
    pagination: PaginationDep,
    response: Response,
    kind: Annotated[ItemKind | None, Query(description="Only favorites of this kind")] = None,
) -> Page[FavoriteRead]:
    _no_store(response)
    return await service.list_favorites(
        user.id, kind, page=pagination.page, page_size=pagination.page_size
    )


@router.get(
    "/ids",
    response_model=FavoriteKeysRead,
    summary="List which items the signed-in user saved as favorites (kinds and ids only)",
    operation_id="list_favorite_ids",
)
async def list_favorite_ids(
    user: RequiredUserDep, service: FavoriteServiceDep, response: Response
) -> FavoriteKeysRead:
    _no_store(response)
    return await service.keys(user.id)


@router.put(
    "/{kind}/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Save a skill, agent or workflow as a favorite",
    description=(
        "Saving one that is already a favorite changes nothing. Fails with "
        "`favorites_limit_reached` when the user has as many favorites as allowed."
    ),
    operation_id="add_favorite",
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def add_favorite(
    kind: ItemKind, item_id: str, user: RequiredUserDep, service: FavoriteServiceDep
) -> Response:
    await service.add(user.id, kind, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{kind}/{item_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Remove a favorite",
    description="Removing one that isn't a favorite changes nothing.",
    operation_id="remove_favorite",
    responses={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse}},
)
async def remove_favorite(
    kind: ItemKind, item_id: str, user: RequiredUserDep, service: FavoriteServiceDep
) -> Response:
    await service.remove(user.id, kind, item_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
