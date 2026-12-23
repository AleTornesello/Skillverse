import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import PyMongoError

from app.api.errors import register_exception_handlers
from app.api.pages import create_pages_router
from app.api.request_logging import RequestLoggingMiddleware
from app.api.router import API_PREFIX, api_router
from app.api.web import create_web_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.client import MongoDocument, create_client, get_database
from app.db.indexes import ensure_indexes
from app.integrations.oauth.registry import build_oauth_providers
from app.services.migrations import MigrationError, apply_pending_migrations

logger = logging.getLogger(__name__)


async def _apply_migrations(db: AsyncDatabase[MongoDocument]) -> None:
    # A failed migration is logged and retried on the next start, but must not take the
    # read-only catalog offline: every migration is idempotent and safe to re-run.
    try:
        await apply_pending_migrations(db)
    except (MigrationError, PyMongoError):
        logger.exception("migrations failed; serving with the current data")


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        # Again: `fastapi run` imports the app before uvicorn sets up its own loggers, whose access
        # log holds the visitors' IP addresses and full URLs.
        configure_logging(settings.log_level)
        client = create_client(settings)
        app.state.mongo_client = client
        app.state.db = get_database(client, settings)
        try:
            await ensure_indexes(app.state.db)
            if settings.run_migrations_on_startup:
                await _apply_migrations(app.state.db)
            logger.info(
                "application started",
                extra={
                    "serves_web_app": settings.web_dist_dir is not None,
                    "oauth_providers": sorted(app.state.oauth_providers),
                    "scans_enabled": bool(settings.github_token and settings.cron_secret),
                },
            )
            yield
        finally:
            await client.close()

    app = FastAPI(
        title=settings.app_name,
        openapi_url=f"{API_PREFIX}/openapi.json",
        docs_url=f"{API_PREFIX}/docs",
        redoc_url=None,
        lifespan=lifespan,
    )
    app.state.settings = settings
    app.state.oauth_providers = build_oauth_providers(settings)
    register_exception_handlers(app)
    app.add_middleware(RequestLoggingMiddleware)
    app.include_router(api_router)

    # Page routes give link previews their meta tags; when the API serves the web app, they
    # fill the app's own `index.html`.
    web_router = None
    index_html = None
    if settings.web_dist_dir is not None:
        web_router = create_web_router(settings.web_dist_dir)
        index_html = (settings.web_dist_dir / "index.html").read_text(encoding="utf-8")
    app.include_router(create_pages_router(index_html))

    # Registered last: its catch-all route must not shadow the API or page routes.
    if web_router is not None:
        app.include_router(web_router)

    return app


app = create_app()
