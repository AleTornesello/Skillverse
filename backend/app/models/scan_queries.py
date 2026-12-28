"""Scan queries: the GitHub code searches that discover repositories. Admins manage them."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

# GitHub refuses longer searches.
MAX_QUERY_LENGTH = 256

QueryText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_QUERY_LENGTH)
]


class ScanQueryDocument(BaseModel):
    """Mongo shape of a document in the `scan_queries` collection (without `_id`)."""

    # Unique key: a code search "dork", e.g. `filename:SKILL.md`.
    query: str
    # Scans skip a disabled query, but keep the items it found.
    enabled: bool = True
    created_at: datetime
    updated_at: datetime


class ScanQueryCreate(BaseModel):
    query: QueryText = Field(description="GitHub code search, e.g. `filename:SKILL.md`")
    enabled: bool = True


class ScanQueryUpdate(BaseModel):
    """What to change; a field that is left out, or null, stays as it is."""

    query: QueryText | None = None
    enabled: bool | None = None


class ScanQueryRead(BaseModel):
    id: str
    query: str
    enabled: bool
    created_at: datetime
    updated_at: datetime
