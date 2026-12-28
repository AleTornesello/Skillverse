from fastapi import APIRouter

from app.api import (
    auth,
    categories,
    favorites,
    health,
    index_jobs,
    reports,
    repositories,
    scan_queries,
    stats,
)
from app.api.items import create_items_router
from app.models.catalog import ItemKind

API_PREFIX = "/api/v1"

api_router = APIRouter(prefix=API_PREFIX)
api_router.include_router(health.router)
api_router.include_router(categories.router)
for _kind in ItemKind:
    api_router.include_router(create_items_router(_kind))
api_router.include_router(repositories.router)
api_router.include_router(index_jobs.router)
api_router.include_router(scan_queries.router)
api_router.include_router(stats.router)
api_router.include_router(auth.router)
api_router.include_router(favorites.router)
api_router.include_router(reports.router)
