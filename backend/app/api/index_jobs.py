"""GitHub scans over HTTP: the scheduler and admins start them; the web app shows the
last one to everybody and all of them to admins."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Response, status
from fastapi.exceptions import RequestValidationError

from app.api.dependencies import DatabaseDep, IndexJobServiceDep, SettingsDep, require_permission
from app.api.params import PaginationDep
from app.core.errors import ScanFailedError
from app.core.permissions import Permission
from app.core.security import verify_cron_secret
from app.models.catalog import Page
from app.models.errors import ErrorResponse
from app.models.index_job import (
    IndexJobDetailRead,
    IndexJobRead,
    IndexJobRunRead,
    IndexJobStatus,
    ScanOptionsRead,
)
from app.services.indexer import DEFAULT_SEARCH_PAGE_SIZE, SEARCH_MAX_RESULTS
from app.services.scan import SearchRange, ensure_scan_configured, run_scan

router = APIRouter(prefix="/index-jobs", tags=["index-jobs"])

MAX_PAGES = 10
MAX_PAGE_SIZE = 100


def _invalid_query(name: str, message: str) -> RequestValidationError:
    return RequestValidationError([{"type": "value_error", "loc": ("query", name), "msg": message}])


def get_search_range(
    settings: SettingsDep,
    start_page: Annotated[
        int | None,
        Query(
            ge=1,
            description=(
                "Search result page every query starts at, counted in pages of `page_size`. "
                "Later scans continue from there. Default: where the previous scan stopped"
            ),
        ),
    ] = None,
    pages: Annotated[
        int | None,
        Query(
            ge=1,
            le=MAX_PAGES,
            description="Result pages to read per query. Default: `GITHUB_SEARCH_MAX_PAGES`",
        ),
    ] = None,
    page_size: Annotated[
        int | None,
        Query(ge=1, le=MAX_PAGE_SIZE, description="Results per page. Default: 50"),
    ] = None,
    queries: Annotated[
        list[int] | None,
        Query(
            description=(
                "Indexes of the queries to search, from 0, in the order of "
                "`GITHUB_SCAN_QUERIES`. Repeat it to pick several. Default: all of them"
            ),
        ),
    ] = None,
) -> SearchRange:
    last_page = SEARCH_MAX_RESULTS // (page_size or DEFAULT_SEARCH_PAGE_SIZE)
    if start_page is not None and start_page > last_page:
        message = (
            f"GitHub returns at most {SEARCH_MAX_RESULTS} results: with this page size, the "
            f"last page is {last_page}"
        )
        raise _invalid_query("start_page", message)
    last_query = len(settings.github_scan_queries) - 1
    if queries is not None and not all(0 <= index <= last_query for index in queries):
        raise _invalid_query("queries", f"Each index must be between 0 and {last_query}")
    return SearchRange(
        start_page=start_page,
        pages=pages,
        page_size=page_size,
        queries=None if queries is None else frozenset(queries),
    )


@router.post(
    "",
    response_model=IndexJobRunRead,
    summary="Run one GitHub scan (scheduled job, needs the CRON_SECRET bearer token)",
    operation_id="run_index_job",
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_502_BAD_GATEWAY: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def run_index_job(
    db: DatabaseDep,
    settings: SettingsDep,
    search: Annotated[SearchRange, Depends(get_search_range)],
    authorization: Annotated[str | None, Header()] = None,
) -> IndexJobRunRead:
    verify_cron_secret(authorization, settings.cron_secret)
    job_status = await run_scan(db, settings, force=False, search=search)
    if job_status is IndexJobStatus.FAILED:
        raise ScanFailedError("The scan failed; see the index_jobs collection for details")
    return IndexJobRunRead(status=job_status)


@router.post(
    "/manual",
    response_model=IndexJobRunRead,
    status_code=status.HTTP_202_ACCEPTED,
    summary="Start one GitHub scan (admins only)",
    description=(
        "Answers at once; the scan runs in the background. Follow it in the list of index jobs."
    ),
    operation_id="start_index_job",
    dependencies=[Depends(require_permission(Permission.INDEX_JOBS_RUN))],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
        status.HTTP_409_CONFLICT: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
        status.HTTP_503_SERVICE_UNAVAILABLE: {"model": ErrorResponse},
    },
)
async def start_index_job(
    db: DatabaseDep,
    settings: SettingsDep,
    service: IndexJobServiceDep,
    search: Annotated[SearchRange, Depends(get_search_range)],
    background: BackgroundTasks,
) -> IndexJobRunRead:
    # Checked here, as nobody sees an error raised in the background.
    ensure_scan_configured(settings)
    await service.ensure_no_scan_running()
    # Runs after the response is sent. Vercel keeps the function alive until it ends, within
    # `maxDuration`, just as for a scheduled scan.
    background.add_task(run_scan, db, settings, force=False, search=search)
    return IndexJobRunRead(status=IndexJobStatus.RUNNING)


@router.get(
    "/options",
    response_model=ScanOptionsRead,
    summary="Get what can be chosen when starting a scan (admins only)",
    operation_id="get_scan_options",
    dependencies=[Depends(require_permission(Permission.INDEX_JOBS_RUN))],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
    },
)
async def get_scan_options(settings: SettingsDep, response: Response) -> ScanOptionsRead:
    response.headers["Cache-Control"] = "no-store"
    return ScanOptionsRead(
        queries=settings.github_scan_queries,
        default_pages=settings.github_search_max_pages,
        max_pages=MAX_PAGES,
        default_page_size=DEFAULT_SEARCH_PAGE_SIZE,
        max_page_size=MAX_PAGE_SIZE,
        max_results=SEARCH_MAX_RESULTS,
    )


@router.get(
    "",
    response_model=Page[IndexJobDetailRead],
    summary="List every scan, last started first (admins only)",
    operation_id="list_index_jobs",
    dependencies=[Depends(require_permission(Permission.INDEX_JOBS_READ))],
    responses={
        status.HTTP_401_UNAUTHORIZED: {"model": ErrorResponse},
        status.HTTP_403_FORBIDDEN: {"model": ErrorResponse},
        status.HTTP_422_UNPROCESSABLE_CONTENT: {"model": ErrorResponse},
    },
)
async def list_index_jobs(
    service: IndexJobServiceDep, pagination: PaginationDep, response: Response
) -> Page[IndexJobDetailRead]:
    response.headers["Cache-Control"] = "no-store"
    return await service.list_jobs(page=pagination.page, page_size=pagination.page_size)


@router.get(
    "/latest",
    response_model=IndexJobRead,
    summary="Get the last finished scan",
    description=(
        "The most recent scan that finished and saved its progress. A partial scan (stopped by "
        "the time budget or the rate limit, resumed by the next run) counts; a failed one does "
        "not."
    ),
    operation_id="get_latest_index_job",
    responses={status.HTTP_404_NOT_FOUND: {"model": ErrorResponse}},
)
async def get_latest_index_job(service: IndexJobServiceDep) -> IndexJobRead:
    return await service.get_last_scan()
