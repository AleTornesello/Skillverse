"""FastAPI dependencies that wire repositories and services for request handlers."""

from typing import Annotated, cast

from fastapi import Depends, Request
from pymongo.asynchronous.database import AsyncDatabase

from app.core.config import Settings
from app.db.client import MongoDocument
from app.models.catalog import ItemKind
from app.repositories.index_jobs import IndexJobRepository
from app.repositories.items import ItemRepository
from app.repositories.source_repositories import SourceRepositoryRepository
from app.services.catalog import CatalogService
from app.services.index_jobs import IndexJobService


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


def get_index_job_service(
    db: Annotated[AsyncDatabase[MongoDocument], Depends(get_db)],
) -> IndexJobService:
    return IndexJobService(IndexJobRepository(db))


IndexJobServiceDep = Annotated[IndexJobService, Depends(get_index_job_service)]
