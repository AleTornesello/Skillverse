from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CatalogServiceDep
from app.api.params import ItemFilterDep, PaginationDep
from app.models.catalog import CategoryRead, ItemKind, Page

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get(
    "",
    response_model=Page[CategoryRead],
    summary="List the categories of skills, agents or workflows, with item counts",
    description=(
        "With filters, only categories holding a matching item are listed, and each count is "
        "the number of matching items."
    ),
    operation_id="list_categories",
)
async def list_categories(
    service: CatalogServiceDep,
    pagination: PaginationDep,
    kind: Annotated[ItemKind, Query(description="Which kind of item to list the categories of")],
    item_filter: ItemFilterDep,
) -> Page[CategoryRead]:
    return await service.list_categories(
        kind, item_filter, page=pagination.page, page_size=pagination.page_size
    )
