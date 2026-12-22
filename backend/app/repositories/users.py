"""Data access for accounts (`users` collection)."""

from datetime import datetime
from typing import Any

from bson import ObjectId
from bson.errors import InvalidId
from pymongo import ReturnDocument
from pymongo.asynchronous.database import AsyncDatabase
from pymongo.errors import DuplicateKeyError

from app.core.errors import ConflictError, UsernameTakenError
from app.core.permissions import Role
from app.db import collections
from app.db.client import MongoDocument
from app.models.auth import UserDocument


class StoredUser(UserDocument):
    """A user document with its id (a string, converted at this boundary)."""

    id: str


def _stored(document: MongoDocument) -> StoredUser:
    data: dict[str, Any] = {**document, "id": str(document["_id"])}
    data.pop("_id")
    return StoredUser.model_validate(data)


def _object_id(user_id: str) -> ObjectId | None:
    try:
        return ObjectId(user_id)
    except (InvalidId, TypeError):
        return None


class UserRepository:
    def __init__(self, db: AsyncDatabase[MongoDocument]) -> None:
        self._collection = db[collections.USERS]

    async def create(self, document: UserDocument) -> StoredUser:
        """Insert a user. Raises `UsernameTakenError` when the username is in use, and
        `ConflictError` when one of its OAuth identities already belongs to another user."""
        data = document.model_dump(mode="python")
        try:
            result = await self._collection.insert_one(data)
        except DuplicateKeyError as exc:
            if "username_key" in str(exc.details or exc):
                raise UsernameTakenError("This username is already taken") from exc
            raise ConflictError("This account is already linked to another user") from exc
        return _stored({**data, "_id": result.inserted_id})

    async def get(self, user_id: str) -> StoredUser | None:
        oid = _object_id(user_id)
        if oid is None:
            return None
        document = await self._collection.find_one({"_id": oid})
        return None if document is None else _stored(document)

    async def find_by_username(self, username: str) -> StoredUser | None:
        document = await self._collection.find_one({"username_key": username.lower()})
        return None if document is None else _stored(document)

    async def find_by_identity(self, provider: str, subject: str) -> StoredUser | None:
        document = await self._collection.find_one(
            {"identities": {"$elemMatch": {"provider": provider, "subject": subject}}}
        )
        return None if document is None else _stored(document)

    async def record_login(
        self,
        user_id: str,
        *,
        at: datetime,
        display_name: str | None = None,
        avatar_url: str | None = None,
    ) -> StoredUser | None:
        """Stamp a successful sign-in; refresh the profile fields the provider sent, if any."""
        oid = _object_id(user_id)
        if oid is None:
            return None
        update: dict[str, Any] = {"last_login_at": at, "updated_at": at}
        if display_name is not None:
            update["display_name"] = display_name
        if avatar_url is not None:
            update["avatar_url"] = avatar_url
        document = await self._collection.find_one_and_update(
            {"_id": oid}, {"$set": update}, return_document=ReturnDocument.AFTER
        )
        return None if document is None else _stored(document)

    async def set_role(self, username: str, role: Role, *, at: datetime) -> StoredUser | None:
        document = await self._collection.find_one_and_update(
            {"username_key": username.lower()},
            {"$set": {"role": role, "updated_at": at}},
            return_document=ReturnDocument.AFTER,
        )
        return None if document is None else _stored(document)

    async def fill_missing_roles(self) -> int:
        """Set the `user` role on accounts created before roles existed."""
        result = await self._collection.update_many(
            {"role": {"$exists": False}}, {"$set": {"role": Role.USER}}
        )
        return result.modified_count

    async def delete(self, user_id: str) -> None:
        oid = _object_id(user_id)
        if oid is not None:
            await self._collection.delete_one({"_id": oid})
