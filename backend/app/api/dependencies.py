"""FastAPI dependencies that wire repositories and services for request handlers."""

from collections.abc import AsyncIterator
from typing import Annotated, cast

from fastapi import Depends, Request
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings
from app.db.client import MongoDocument
from app.integrations.github.client import GitHubClient
from app.models.catalog import ItemKind
from app.repositories.index_jobs import IndexJobRepository
from app.repositories.items import ItemRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.catalog import CatalogService
from app.services.downloads import DownloadLimits, DownloadService
from app.services.index_jobs import IndexJobService
from app.services.stats import StatsService


def get_db(request: Request) -> AsyncDatabase[MongoDocument]:
    return cast(AsyncDatabase[MongoDocument], request.app.state.db)


def get_settings(request: Request) -> Settings:
    return cast(Settings, request.app.state.settings)


DatabaseDep = Annotated[AsyncDatabase[MongoDocument], Depends(get_db)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def get_catalog_service(
    db: Annotated[AsyncDatabase[MongoDocument], Depends(get_db)],
) -> CatalogService:
    return CatalogService(
        items={kind: ItemRepository(db, kind) for kind in ItemKind},
        repositories=SourceRepositoryRepository(db),
    )


CatalogServiceDep = Annotated[CatalogService, Depends(get_catalog_service)]


async def get_download_service(
    catalog: CatalogServiceDep, settings: SettingsDep
) -> AsyncIterator[DownloadService]:
    token = settings.github_token.get_secret_value() if settings.github_token else None
    http = GitHubClient.create_http_client(settings.github_api_url, token)
    try:
        yield DownloadService(
            catalog,
            GitHubClient(http, max_backoff_seconds=settings.download_max_backoff_seconds),
            DownloadLimits(
                max_files=settings.download_max_files, max_bytes=settings.download_max_bytes
            ),
        )
    finally:
        await http.aclose()


DownloadServiceDep = Annotated[DownloadService, Depends(get_download_service)]


def get_index_job_service(
    db: Annotated[AsyncDatabase[MongoDocument], Depends(get_db)],
) -> IndexJobService:
    return IndexJobService(IndexJobRepository(db))


IndexJobServiceDep = Annotated[IndexJobService, Depends(get_index_job_service)]


def get_stats_service(
    db: Annotated[AsyncDatabase[MongoDocument], Depends(get_db)],
) -> StatsService:
    return StatsService(
        items={kind: ItemRepository(db, kind) for kind in ItemKind},
        repositories=SourceRepositoryRepository(db),
    )


StatsServiceDep = Annotated[StatsService, Depends(get_stats_service)]


def site_url(request: Request, settings: SettingsDep) -> str:
    """Absolute base URL of the web app, without a trailing slash."""
    if settings.public_site_url:
        return settings.public_site_url.rstrip("/")
    if settings.vercel_project_production_url:
        return f"https://{settings.vercel_project_production_url.strip('/')}"
    return str(request.base_url).rstrip("/")


SiteUrlDep = Annotated[str, Depends(site_url)]
