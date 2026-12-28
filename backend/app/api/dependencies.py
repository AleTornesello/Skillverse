"""FastAPI dependencies that wire repositories and services for request handlers."""

from collections.abc import AsyncIterator, Awaitable, Callable
from datetime import timedelta
from typing import Annotated, cast

from fastapi import Depends, Request
from pymongo.asynchronous.database import AsyncDatabase

from app.core.client_ip import client_key
from app.core.config import Settings
from app.core.errors import ForbiddenError, UnauthorizedError
from app.core.permissions import Permission
from app.db.client import MongoDocument
from app.integrations.github.client import GitHubClient
from app.integrations.oauth.base import OAuthProvider
from app.models.auth import UserRead
from app.models.catalog import ItemKind
from app.repositories.favorites import FavoriteRepository
from app.repositories.index_jobs import IndexJobRepository
from app.repositories.items import ItemRepository
from app.repositories.rate_limits import RateLimitRepository
from app.repositories.reports import ReportRepository
from app.repositories.scan_queries import ScanQueryRepository
from app.repositories.sessions import SessionRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.repositories.users import UserRepository
from app.services.auth import AuthService
from app.services.catalog import CatalogService
from app.services.downloads import DownloadLimits, DownloadService
from app.services.favorites import FavoriteService
from app.services.index_jobs import IndexJobService
from app.services.reports import ReportService
from app.services.scan_queries import ScanQueryService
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
        favorites=FavoriteRepository(db),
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


def get_scan_query_service(db: DatabaseDep) -> ScanQueryService:
    return ScanQueryService(ScanQueryRepository(db))


ScanQueryServiceDep = Annotated[ScanQueryService, Depends(get_scan_query_service)]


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


# Cookie holding the session token. HttpOnly, so page scripts never see it.
SESSION_COOKIE = "skillverse_session"


def get_oauth_providers(request: Request) -> dict[str, OAuthProvider]:
    return cast(dict[str, OAuthProvider], request.app.state.oauth_providers)


def get_auth_service(
    db: DatabaseDep,
    settings: SettingsDep,
    providers: Annotated[dict[str, OAuthProvider], Depends(get_oauth_providers)],
) -> AuthService:
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else None
    return AuthService(
        UserRepository(db),
        SessionRepository(db),
        session_ttl=timedelta(days=settings.auth_session_days),
        providers=providers,
        state_secret=secret,
        favorites=FavoriteRepository(db),
        reports=ReportRepository(db),
    )


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]


async def get_current_user(request: Request, service: AuthServiceDep) -> UserRead | None:
    """The signed-in user, or None for anonymous visitors. Browsing never requires sign-in."""
    return await service.current_user(request.cookies.get(SESSION_COOKIE))


CurrentUserDep = Annotated[UserRead | None, Depends(get_current_user)]


async def require_user(user: CurrentUserDep) -> UserRead:
    """Guard for user-only endpoints: answers 401 `unauthorized` to anonymous visitors.

    Use `user: RequiredUserDep` as a parameter, or `dependencies=[Depends(require_user)]` on a
    route or router that does not need the user itself.
    """
    if user is None:
        raise UnauthorizedError("Sign in to do this")
    return user


RequiredUserDep = Annotated[UserRead, Depends(require_user)]


def require_permission(permission: Permission) -> Callable[[UserRead], Awaitable[UserRead]]:
    """Guard for endpoints that need a permission: answers 401 `unauthorized` to anonymous
    visitors and 403 `forbidden` to users whose role does not grant it.

    Use `dependencies=[Depends(require_permission(Permission.X))]` on a route or router.
    """

    async def check(user: RequiredUserDep) -> UserRead:
        if permission not in user.permissions:
            raise ForbiddenError("Your account is not allowed to do this")
        return user

    return check


def get_favorite_service(db: DatabaseDep) -> FavoriteService:
    return FavoriteService(
        FavoriteRepository(db), {kind: ItemRepository(db, kind) for kind in ItemKind}
    )


FavoriteServiceDep = Annotated[FavoriteService, Depends(get_favorite_service)]


def get_client_key(request: Request, settings: SettingsDep) -> str:
    """Tells anonymous visitors apart, for rate limits (see `client_key`)."""
    address = request.client.host if request.client else ""
    if settings.vercel_project_production_url:
        # Vercel sets this header itself. Elsewhere a visitor could send any value.
        address = request.headers.get("x-vercel-forwarded-for", address)
    secret = settings.auth_secret.get_secret_value() if settings.auth_secret else ""
    return client_key(address, secret)


ClientKeyDep = Annotated[str, Depends(get_client_key)]


def get_report_service(db: DatabaseDep) -> ReportService:
    return ReportService(
        ReportRepository(db),
        {kind: ItemRepository(db, kind) for kind in ItemKind},
        RateLimitRepository(db),
    )


ReportServiceDep = Annotated[ReportService, Depends(get_report_service)]
