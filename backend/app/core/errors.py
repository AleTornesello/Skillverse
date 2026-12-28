"""Domain exceptions raised by services. They are mapped to HTTP responses in `app.api.errors`."""


class DomainError(Exception):
    """Base class for errors raised by the service layer."""

    code = "domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    code = "not_found"


class ScanNotConfiguredError(DomainError):
    """The GitHub scan cannot run because a required setting (e.g. `GITHUB_TOKEN`) is missing."""

    code = "scan_not_configured"


class ScanFailedError(DomainError):
    """The GitHub scan ran but failed (e.g. code search rejected the query)."""

    code = "scan_failed"


class UnauthorizedError(DomainError):
    code = "unauthorized"


class ForbiddenError(DomainError):
    """The user is signed in, but their role does not allow the action."""

    code = "forbidden"


class DownloadTooLargeError(DomainError):
    """The item's files exceed the download limits (file count or total size)."""

    code = "download_too_large"


class SourceUnavailableError(DomainError):
    """GitHub could not serve the item's files (rate limited or failing)."""

    code = "source_unavailable"


class RateLimitedError(DomainError):
    """The visitor did this too many times in a short while."""

    code = "rate_limited"


class ConflictError(DomainError):
    """The request clashes with existing data (e.g. a username already in use)."""

    code = "conflict"


class ScanRunningError(ConflictError):
    """Another scan has not finished yet."""

    code = "scan_running"


class ScanQueryExistsError(ConflictError):
    code = "scan_query_exists"


class UsernameTakenError(ConflictError):
    code = "username_taken"


class FavoritesLimitError(ConflictError):
    """The user already has as many favorites as allowed."""

    code = "favorites_limit_reached"


class InvalidCredentialsError(UnauthorizedError):
    code = "invalid_credentials"


class OAuthError(DomainError):
    """Sign-in with an OAuth provider failed (bad state, refused code, unreadable profile)."""

    code = "oauth_failed"
