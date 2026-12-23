"""Browse endpoints for each item kind: `/skills`, `/agents`, `/workflows` and `/{kind}s/{id}`."""

from dataclasses import replace
from enum import StrEnum
from typing import Annotated

from fastapi import APIRouter, Query, Response, status

from app.api.dependencies import CatalogServiceDep, DownloadServiceDep
from app.api.params import MAX_PAGE_SIZE, FavoritesOfDep, ItemFilterDep, PaginationDep
from app.models.catalog import CatalogItemRead, CatalogItemSummary, ItemKind, Page
from app.models.errors import ErrorResponse
from app.repositories.items import ItemSort


class ItemListSort(StrEnum):
    NAME = ItemSort.NAME.value
    RECENT = ItemSort.RECENT.value
    UPDATED = ItemSort.UPDATED.value
    STARS_DESC = ItemSort.STARS_DESC.value
    STARS_ASC = ItemSort.STARS_ASC.value
    RELEVANCE = ItemSort.RELEVANCE.value


def create_items_router(kind: ItemKind) -> APIRouter:
    plural = f"{kind.value}s"
    router = APIRouter(prefix=f"/{plural}", tags=[plural])

    @router.get(
        "",
        response_model=Page[CatalogItemSummary],
        responses={status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse}},
        summary=f"List {plural}",
        operation_id=f"list_{plural}",
    )
    async def list_items(
        service: CatalogServiceDep,
        pagination: PaginationDep,
        item_filter: ItemFilterDep,
        favorites_of: FavoritesOfDep,
        category: Annotated[str | None, Query(max_length=100)] = None,
        subcategory: Annotated[
            str | None,
            Query(max_length=100, description="A sub-category of `category`, by slug"),
        ] = None,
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
            replace(item_filter, category=category, subcategory=subcategory),
            sort=ItemSort(sort.value),
            page=pagination.page,
            page_size=pagination.page_size,
            per_repo=per_repo,
            favorites_of=favorites_of,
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

    file_description = {
        ItemKind.SKILL: "a zip of the skill's folder, with the folder at the archive's root",
        ItemKind.AGENT: "the agent's definition file",
        ItemKind.WORKFLOW: "the workflow's Markdown file, to compile with `gh aw compile`",
    }[kind]
    file_media_types = (
        ["application/zip"]
        if kind is ItemKind.SKILL
        else ["text/markdown", "application/toml", "text/plain"]
    )

    @router.get(
        "/{item_id}/download",
        response_class=Response,
        responses={
            status.HTTP_200_OK: {
                "description": f"The {kind.value} as a file: {file_description}",
                "content": {
                    media_type: {"schema": {"type": "string", "format": "binary"}}
                    for media_type in file_media_types
                },
            },
            status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
            status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
            status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
        },
        summary=f"Download one {kind.value} ({file_description}), read from GitHub",
        description=(
            "The files are read from GitHub at the commit the item was indexed from. Fails "
            "with `download_too_large` when they exceed the download limits, and with "
            "`source_unavailable` when GitHub is rate limiting or failing."
        ),
        operation_id=f"download_{kind.value}",
    )
    async def download_item(item_id: str, service: DownloadServiceDep) -> Response:
        download = await service.download(kind, item_id)
        return Response(
            content=download.content,
            media_type=download.media_type,
            headers={
                "Content-Disposition": f'attachment; filename="{download.filename}"',
                # Repository content is untrusted: never let a browser render it as a page.
                "X-Content-Type-Options": "nosniff",
                "Cache-Control": "public, max-age=3600",
            },
        )

    return router
