"""The GitHub code searches that scans run, managed by admins."""

from fastapi import APIRouter, Depends, Response, status

from app.api.dependencies import ScanQueryServiceDep, require_permission
from app.api.params import PaginationDep
from app.core.permissions import Permission
from app.models.catalog import Page
from app.models.errors import ErrorResponse
from app.models.scan_queries import ScanQueryCreate, ScanQueryRead, ScanQueryUpdate

router = APIRouter(
    prefix="/scan-queries",
    tags=["scan-queries"],
    dependencies=[Depends(require_permission(Permission.SCAN_QUERIES_MANAGE))],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)


@router.get(
    "",
    response_model=Page[ScanQueryRead],
    summary="List every scan query, oldest first (admins only)",
    operation_id="list_scan_queries",
)
async def list_scan_queries(
    service: ScanQueryServiceDep, pagination: PaginationDep, response: Response
) -> Page[ScanQueryRead]:
    response.headers["Cache-Control"] = "no-store"
    return await service.list_queries(page=pagination.page, page_size=pagination.page_size)


@router.post(
    "",
    response_model=ScanQueryRead,
    status_code=status.HTTP_201_CREATED,
    summary="Add a scan query (admins only)",
    operation_id="create_scan_query",
    responses={status.HTTP_409_CONFLICT: {"model": ErrorResponse}},
)
async def create_scan_query(data: ScanQueryCreate, service: ScanQueryServiceDep) -> ScanQueryRead:
    return await service.create(data)


@router.patch(
    "/{query_id}",
    response_model=ScanQueryRead,
    summary="Edit, enable or disable a scan query (admins only)",
    description=(
        "Scans skip a disabled query but keep the items it found. After its text changes, the "
        "next scan deletes the items that no query, enabled or not, matches any more."
    ),
    operation_id="update_scan_query",
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
    },
)
async def update_scan_query(
    query_id: str, data: ScanQueryUpdate, service: ScanQueryServiceDep
) -> ScanQueryRead:
    return await service.update(query_id, data)


@router.delete(
    "/{query_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Remove a scan query (admins only)",
    description="The next scan deletes the items that no other query, enabled or not, matches.",
    operation_id="delete_scan_query",
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
async def delete_scan_query(query_id: str, service: ScanQueryServiceDep) -> Response:
    await service.delete(query_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
