"""GitHub scans over HTTP: the scheduler and admins start them; the web app shows the
last one to everybody and all of them to admins."""

from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, Query, Response, status
from fastapi.exceptions import RequestValidationError

from app.api.dependencies import (
    DatabaseDep,
    IndexJobServiceDep,
    ScanQueryServiceDep,
    SettingsDep,
    require_permission,
)
from app.api.params import PaginationDep
from app.core.config import Settings
from app.core.errors import ScanFailedError, ScanNotConfiguredError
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
from app.services.scan import NO_QUERY_MESSAGE, SearchRange, ensure_scan_configured, run_scan
from app.services.scan_queries import ScanQueryService

router = APIRouter(prefix="/index-jobs", tags=["index-jobs"])

MAX_PAGES = 10
MAX_PAGE_SIZE = 100


def _invalid_query(name: str, message: str) -> RequestValidationError:
    return RequestValidationError([{"type": "value_error", "loc": ("query", name), "msg": message}])


def get_search_range(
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
        list[str] | None,
        Query(
            description=(
                "Ids of the enabled scan queries to search. Repeat it to pick several. Default: "
                "all of them"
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
    return SearchRange(
        start_page=start_page,
        pages=pages,
        page_size=page_size,
        queries=None if queries is None else frozenset(queries),
    )


async def _ensure_can_scan(
    settings: Settings, scan_queries: ScanQueryService, search: SearchRange
) -> None:
    """Refuse a scan that could not run, or that picks queries it cannot search."""
    ensure_scan_configured(settings)
    enabled = {query.id for query in await scan_queries.list_enabled()}
    if not enabled:
        raise ScanNotConfiguredError(NO_QUERY_MESSAGE)
    if search.queries is not None and not search.queries <= enabled:
        raise _invalid_query("queries", "Each one must be the id of an enabled scan query")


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
    scan_queries: ScanQueryServiceDep,
    search: Annotated[SearchRange, Depends(get_search_range)],
    authorization: Annotated[str | None, Header()] = None,
) -> IndexJobRunRead:
    verify_cron_secret(authorization, settings.cron_secret)
    await _ensure_can_scan(settings, scan_queries, search)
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
    scan_queries: ScanQueryServiceDep,
    search: Annotated[SearchRange, Depends(get_search_range)],
    background: BackgroundTasks,
) -> IndexJobRunRead:
    # Checked here, as nobody sees an error raised in the background.
    await _ensure_can_scan(settings, scan_queries, search)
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
async def get_scan_options(
    settings: SettingsDep, scan_queries: ScanQueryServiceDep, response: Response
) -> ScanOptionsRead:
    response.headers["Cache-Control"] = "no-store"
    return ScanOptionsRead(
        queries=await scan_queries.list_enabled(),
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
