from fastapi import APIRouter

from app.models.health import HealthRead

router = APIRouter(tags=["health"])


@router.get("/health", response_model=HealthRead, summary="Liveness check")
async def health() -> HealthRead:
    # Deliberately dependency-free (no database round-trip) so it stays fast.
    return HealthRead(status="ok")
