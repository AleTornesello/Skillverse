"""Domain exceptions raised by services. They are mapped to HTTP responses in `app.api.errors`."""


class DomainError(Exception):
    """Base class for errors raised by the service layer."""

    code = "domain_error"

    def __init__(self, message: str) -> None:
        super().__init__(message)
        self.message = message


class NotFoundError(DomainError):
    code = "not_found"
