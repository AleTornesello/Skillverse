"""Reports: problems visitors found with a skill, agent or workflow."""

from datetime import datetime
from enum import StrEnum
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.models.catalog import ItemKind

MAX_MESSAGE_LENGTH = 200


class ReportReason(StrEnum):
    # Steals data, runs harmful commands, hides instructions...
    MALICIOUS = "malicious"
    # Does not work, or relies on something that no longer exists.
    BROKEN = "broken"
    # The name, description or category do not match what it does.
    MISLEADING = "misleading"
    # Spam, or offensive content.
    INAPPROPRIATE = "inappropriate"
    # Copied without permission or against its license.
    COPYRIGHT = "copyright"


class ReportDocument(BaseModel):
    """Mongo shape of a document in the `reports` collection (without `_id`).

    `(user_id, kind, item_id)` is its unique key when a signed-in user sent it. Without an
    account there is no `user_id`, and nothing else says who sent it.
    """

    user_id: str | None = None
    kind: ItemKind
    item_id: str
    # Copied from the item, so the report still says what it was about once the item is gone.
    item_name: str
    repo_full_name: str
    reason: ReportReason
    message: str | None = None
    # When an admin marked it as read; not set while it is unread.
    read_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class ReportCreate(BaseModel):
    kind: ItemKind
    item_id: str = Field(max_length=64)
    reason: ReportReason
    message: Annotated[
        str, StringConstraints(strip_whitespace=True, max_length=MAX_MESSAGE_LENGTH)
    ] = Field(default="", description="Optional details, in the visitor's words")


class ReportRead(BaseModel):
    """A report, without who sent it."""

    id: str
    kind: ItemKind
    item_id: str
    item_name: str
    repo_full_name: str
    reason: ReportReason
    message: str | None = None
    # When an admin marked it as read, or null while it is unread.
    read_at: datetime | None = None
    created_at: datetime
    # When it was last sent: a signed-in user can send it again, with another reason or message.
    updated_at: datetime
