from typing import Annotated

from fastapi import APIRouter, Query, status

from app.api.dependencies import CatalogServiceDep
from app.api.params import FavoritesOfDep, ItemFilterDep, PaginationDep
from app.models.catalog import CategoryRead, ItemKind, Page
from app.models.errors import ErrorResponse

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get(
    "",
    response_model=Page[CategoryRead],
    summary="List the categories of skills, agents or workflows, with item counts",
    description=(
        "With filters, only categories holding a matching item are listed, and each count is "
        "the number of matching items. Categories that are divided also list their sub-categories."
    ),
    operation_id="list_categories",
    responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
)
async def list_categories(
    service: CatalogServiceDep,
    pagination: PaginationDep,
    kind: Annotated[ItemKind, Query(description="Which kind of item to list the categories of")],
    item_filter: ItemFilterDep,
    favorites_of: FavoritesOfDep,
) -> Page[CategoryRead]:
    return await service.list_categories(
        kind,
        item_filter,
        page=pagination.page,
        page_size=pagination.page_size,
        favorites_of=favorites_of,
    )
