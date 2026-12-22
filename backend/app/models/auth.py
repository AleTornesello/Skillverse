"""Accounts, sessions and sign-in providers."""

from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, Field, StringConstraints

from app.core.permissions import Permission, Role

USERNAME_PATTERN = r"^[A-Za-z0-9_-]{3,32}$"

Username = Annotated[str, StringConstraints(strip_whitespace=True, pattern=USERNAME_PATTERN)]
# The upper bound keeps hashing cheap for absurdly long inputs.
Password = Annotated[str, StringConstraints(min_length=8, max_length=128)]


class OAuthIdentity(BaseModel):
    """A link between a user and an account at an OAuth provider."""

    provider: str
    # The provider's stable id for the account (e.g. Google's `sub`), never the email.
    subject: str
    email: str | None = None
    linked_at: datetime


class UserDocument(BaseModel):
    """Mongo shape of a document in the `users` collection (without `_id`)."""

    username: str
    # Lowercase username: the unique key, so names differing only in case cannot coexist.
    username_key: str
    # None for accounts created through an OAuth provider.
    password_hash: str | None = None
    display_name: str | None = None
    avatar_url: str | None = None
    identities: list[OAuthIdentity] = Field(default_factory=list)
    role: Role = Role.USER
    last_login_at: datetime | None = None
    created_at: datetime
    updated_at: datetime


class UserCreate(BaseModel):
    """Sign-up with a username and password."""

    username: Username = Field(
        description="3 to 32 letters, digits, `_` or `-`; unique regardless of case"
    )
    password: Password = Field(description="8 to 128 characters")


class LoginRequest(BaseModel):
    username: str = Field(max_length=64)
    password: str = Field(max_length=128)


class UserRead(BaseModel):
    """The signed-in user, as shown to themselves."""

    id: str
    username: str
    display_name: str | None
    avatar_url: str | None
    has_password: bool
    # Names of the OAuth providers linked to the account (e.g. `["google"]`).
    providers: list[str]
    role: Role
    # What the role allows, so the web app does not repeat the mapping.
    permissions: list[Permission]
    created_at: datetime


class SessionDocument(BaseModel):
    """Mongo shape of a document in the `sessions` collection (without `_id`)."""

    # SHA-256 of the cookie's token: a leaked database does not leak usable sessions.
    token_hash: str
    user_id: str
    created_at: datetime
    # Mongo's TTL index deletes the session once this passes.
    expires_at: datetime


class AuthProviderRead(BaseModel):
    """An OAuth provider the web app can offer as a sign-in button."""

    name: str
    label: str
    # Starts the sign-in: navigate the browser here (not a fetch), adding `?next=/path`.
    authorize_url: str


class AuthProvidersRead(BaseModel):
    items: list[AuthProviderRead]
