import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.api.errors import register_exception_handlers
from app.api.router import API_PREFIX, api_router
from app.api.web import create_web_router
from app.core.config import Settings, get_settings
from app.core.logging import configure_logging
from app.db.client import create_client, get_database
from app.db.indexes import ensure_indexes

logger = logging.getLogger(__name__)


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or get_settings()
    configure_logging(settings.log_level)

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        client = create_client(settings)
        app.state.mongo_client = client
        app.state.db = get_database(client, settings)
        try:
            await ensure_indexes(app.state.db)
            logger.info("application started")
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
    register_exception_handlers(app)
    app.include_router(api_router)

    # Registered last: its catch-all route must not shadow the API routes.
    if settings.web_dist_dir is not None:
        app.include_router(create_web_router(settings.web_dist_dir))

    return app


app = create_app()
