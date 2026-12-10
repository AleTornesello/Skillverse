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


@router.get(
    "/skills",
    response_model=Page[CatalogItemSummary],
    responses=_NOT_FOUND,
    summary="List a repository's skills, ordered by category then name",
    operation_id="list_repository_skills",
)
async def list_repository_skills(
    owner: str, name: str, service: CatalogServiceDep, pagination: PaginationDep
) -> Page[CatalogItemSummary]:
    return await service.list_repository_items(
        f"{owner}/{name}", ItemKind.SKILL, page=pagination.page, page_size=pagination.page_size
    )


@router.get(
    "/agents",
    response_model=Page[CatalogItemSummary],
    responses=_NOT_FOUND,
    summary="List a repository's agents, ordered by category then name",
    operation_id="list_repository_agents",
)
async def list_repository_agents(
    owner: str, name: str, service: CatalogServiceDep, pagination: PaginationDep
) -> Page[CatalogItemSummary]:
    return await service.list_repository_items(
        f"{owner}/{name}", ItemKind.AGENT, page=pagination.page, page_size=pagination.page_size
    )
