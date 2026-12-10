from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CatalogServiceDep
from app.api.params import PaginationDep
from app.models.catalog import CategoryRead, ItemKind, ModelFamily, Page

router = APIRouter(prefix="/categories", tags=["categories"])


@router.get(
    "",
    response_model=Page[CategoryRead],
    summary="List the categories of skills or agents, with item counts",
    operation_id="list_categories",
)
async def list_categories(
    service: CatalogServiceDep,
    pagination: PaginationDep,
    kind: Annotated[ItemKind, Query(description="Whether to list skill or agent categories")],
    model_family: ModelFamily | None = None,
) -> Page[CategoryRead]:
    return await service.list_categories(
        kind, model_family=model_family, page=pagination.page, page_size=pagination.page_size
    )
