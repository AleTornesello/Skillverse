"""Repository (project) detail: metadata plus the skills and agents it contains."""

from typing import Any

from fastapi import APIRouter

from app.api.dependencies import CatalogServiceDep
from app.api.params import PaginationDep
from app.models.catalog import CatalogItemSummary, ItemKind, Page, RepositoryRead
from app.models.errors import ErrorResponse

router = APIRouter(prefix="/repositories/{owner}/{name}", tags=["repositories"])

_NOT_FOUND: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse}}


@router.get(
    "",
    response_model=RepositoryRead,
    responses=_NOT_FOUND,
    summary="Get an indexed repository",
    operation_id="get_repository",
)
async def get_repository(owner: str, name: str, service: CatalogServiceDep) -> RepositoryRead:
    return await service.get_repository(f"{owner}/{name}")


def _add_items_route(kind: ItemKind) -> None:
    plural = f"{kind.value}s"

    @router.get(
        f"/{plural}",
        response_model=Page[CatalogItemSummary],
        responses=_NOT_FOUND,
        summary=f"List a repository's {plural}, ordered by category then name",
        operation_id=f"list_repository_{plural}",
    )
    async def list_repository_items(
        owner: str, name: str, service: CatalogServiceDep, pagination: PaginationDep
    ) -> Page[CatalogItemSummary]:
        return await service.list_repository_items(
            f"{owner}/{name}", kind, page=pagination.page, page_size=pagination.page_size
        )


for _kind in ItemKind:
    _add_items_route(_kind)
