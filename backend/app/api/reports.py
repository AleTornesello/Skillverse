"""Reports on skills, agents and workflows: anyone sends them, admins go through them."""

from typing import Any

from fastapi import APIRouter, Depends, Response, status

from app.api.dependencies import (
    ClientKeyDep,
    CurrentUserDep,
    ReportServiceDep,
    require_permission,
)
from app.api.params import PaginationDep
from app.core.permissions import Permission
from app.models.catalog import Page
from app.models.errors import ErrorResponse
from app.models.reports import ReportCreate, ReportRead

router = APIRouter(
    prefix="/reports",
    tags=["reports"],
    responses={status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse}},
)


@router.post(
    "",
    response_model=ReportRead,
    status_code=status.HTTP_201_CREATED,
    summary="Report a problem with a skill, agent or workflow",
    description=(
        "Needs no account. Each IP address may send a few reports an hour, then gets "
        "`rate_limited`. When a signed-in user reports an item again, the new report replaces "
        "the earlier one."
    ),
    operation_id="create_report",
    responses={
        status.HTTP_404_NOT_FOUND: {"model": ErrorResponse},
        status.HTTP_429_TOO_MANY_REQUESTS: {"model": ErrorResponse},
    },
)
async def create_report(
    data: ReportCreate, user: CurrentUserDep, client: ClientKeyDep, service: ReportServiceDep
) -> ReportRead:
    return await service.submit(data, user_id=user.id if user else None, client=client)


_ADMIN_ONLY = [Depends(require_permission(Permission.REPORTS_MANAGE))]
_ADMIN_ERRORS: dict[int | str, dict[str, Any]] = {
    status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
    status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
}


@router.get(
    "",
    response_model=Page[ReportRead],
    summary="List every report, last sent first (admins only)",
    operation_id="list_reports",
    dependencies=_ADMIN_ONLY,
    responses=_ADMIN_ERRORS,
)
async def list_reports(
    service: ReportServiceDep, pagination: PaginationDep, response: Response
) -> Page[ReportRead]:
    response.headers["Cache-Control"] = "no-store"
    return await service.list_reports(page=pagination.page, page_size=pagination.page_size)


@router.put(
    "/{report_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Mark a report as read (admins only)",
    operation_id="mark_report_read",
    dependencies=_ADMIN_ONLY,
    responses={**_ADMIN_ERRORS, status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
async def mark_report_read(report_id: str, service: ReportServiceDep) -> Response:
    await service.mark_read(report_id, read=True)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete(
    "/{report_id}/read",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    summary="Mark a report as unread (admins only)",
    operation_id="mark_report_unread",
    dependencies=_ADMIN_ONLY,
    responses={**_ADMIN_ERRORS, status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
async def mark_report_unread(report_id: str, service: ReportServiceDep) -> Response:
    await service.mark_read(report_id, read=False)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
