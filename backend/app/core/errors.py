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
