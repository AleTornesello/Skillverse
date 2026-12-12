"""Public statistics about the catalog."""

from fastapi import APIRouter, Response

from app.api.dependencies import StatsServiceDep
from app.models.stats import PlatformStatsRead

router = APIRouter(prefix="/stats", tags=["stats"])

# Scans run a few times a day and the totals scan every item: let browsers and the CDN reuse
# them for a while.
_CACHE = "public, max-age=300, s-maxage=900"


@router.get(
    "",
    response_model=PlatformStatsRead,
    summary="Get statistics about the indexed agents, skills, workflows and repositories",
    operation_id="get_platform_stats",
)
async def get_platform_stats(service: StatsServiceDep, response: Response) -> PlatformStatsRead:
    response.headers["Cache-Control"] = _CACHE
    return await service.get_stats()
