"""Browse endpoints for skills and agents: `/skills`, `/skills/{id}`, `/agents`, `/agents/{id}`."""

from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Query

from app.api.dependencies import CatalogServiceDep
from app.api.params import MAX_PAGE_SIZE, PaginationDep
from app.models.catalog import CatalogItemRead, CatalogItemSummary, ItemKind, ModelFamily, Page
from app.models.errors import ErrorResponse
from app.repositories.items import ItemFilter, ItemSort


class ItemListSort(StrEnum):
    NAME = ItemSort.NAME.value
    RECENT = ItemSort.RECENT.value
    RELEVANCE = ItemSort.RELEVANCE.value


def create_items_router(kind: ItemKind) -> APIRouter:
    plural = f"{kind.value}s"
    router = APIRouter(prefix=f"/{plural}", tags=[plural])

    @router.get(
        "",
        response_model=Page[CatalogItemSummary],
        summary=f"List {plural}",
        operation_id=f"list_{plural}",
    )
    async def list_items(
        service: CatalogServiceDep,
        pagination: PaginationDep,
        q: Annotated[str | None, Query(max_length=200, description="Full-text search")] = None,
        category: Annotated[str | None, Query(max_length=100)] = None,
        model_family: ModelFamily | None = None,
        sort: ItemListSort = ItemListSort.NAME,
        per_repo: Annotated[
            int | None,
            Query(
                ge=1,
                le=MAX_PAGE_SIZE,
                description=(
                    "Spread results across repositories: list items in rounds where each "
                    "repository contributes at most this many, so one large repository cannot "
                    "fill a page. Omit to list in plain sort order."
                ),
            ),
        ] = None,
    ) -> Page[CatalogItemSummary]:
        return await service.list_items(
            kind,
            ItemFilter(category=category, model_family=model_family, q=q or None),
            sort=ItemSort(sort.value),
            page=pagination.page,
            page_size=pagination.page_size,
            per_repo=per_repo,
        )

    @router.get(
        "/{item_id}",
        response_model=CatalogItemRead,
        responses={404: {"model": ErrorResponse}},
        summary=f"Get one {kind.value}, including its full definition text",
        operation_id=f"get_{kind.value}",
    )
    async def get_item(item_id: str, service: CatalogServiceDep) -> CatalogItemRead:
        return await service.get_item(kind, item_id)

    return router
