"""Starts a GitHub scan over HTTP. Called by the Vercel schedule, never by the web app."""

from typing import Annotated

from fastapi import APIRouter, Header, status

from app.api.dependencies import DatabaseDep, SettingsDep
from app.core.errors import ScanFailedError
from app.core.security import verify_cron_secret
from app.models.errors import ErrorResponse
from app.models.index_job import IndexJobRunRead, IndexJobStatus
from app.services.scan import run_scan

router = APIRouter(prefix="/index-jobs", tags=["index-jobs"])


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
    authorization: Annotated[str | None, Header()] = None,
) -> IndexJobRunRead:
    verify_cron_secret(authorization, settings.cron_secret)
    job_status = await run_scan(db, settings, force=False)
    if job_status is IndexJobStatus.FAILED:
        raise ScanFailedError("The scan failed; see the index_jobs collection for details")
    return IndexJobRunRead(status=job_status)
