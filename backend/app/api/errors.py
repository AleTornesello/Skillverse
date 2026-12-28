"""Maps exceptions to the API error body: `{"error": {"code": "...", "message": "..."}}`."""

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from app.core.errors import (
    ConflictError,
    DomainError,
    DownloadTooLargeError,
    ForbiddenError,
    NotFoundError,
    RateLimitedError,
    ScanFailedError,
    ScanNotConfiguredError,
    SourceUnavailableError,
    UnauthorizedError,
)
from app.models.errors import ErrorDetail, ErrorResponse

_DOMAIN_STATUS: dict[type[DomainError], int] = {
    NotFoundError: status.HTTP_404_NOT_FOUND,
    UnauthorizedError: status.HTTP_401_UNAUTHORIZED,
    ForbiddenError: status.HTTP_403_FORBIDDEN,
    ConflictError: status.HTTP_409_CONFLICT,
    RateLimitedError: status.HTTP_429_TOO_MANY_REQUESTS,
    ScanFailedError: status.HTTP_502_BAD_GATEWAY,
    ScanNotConfiguredError: status.HTTP_503_SERVICE_UNAVAILABLE,
    DownloadTooLargeError: status.HTTP_422_UNPROCESSABLE_CONTENT,
    SourceUnavailableError: status.HTTP_503_SERVICE_UNAVAILABLE,
}

_HTTP_CODES: dict[int, str] = {
    status.HTTP_404_NOT_FOUND: "not_found",
    status.HTTP_405_METHOD_NOT_ALLOWED: "method_not_allowed",
}


def _error(request: Request, status_code: int, code: str, message: str) -> JSONResponse:
    request.state.error_code = code  # For the request's log line.
    return _response(status_code, code, message)


def _response(status_code: int, code: str, message: str) -> JSONResponse:
    body = ErrorResponse(error=ErrorDetail(code=code, message=message))
    return JSONResponse(status_code=status_code, content=body.model_dump())


def internal_error() -> JSONResponse:
    """The answer to an unexpected exception, which says nothing about it."""
    return _response(
        status.HTTP_500_INTERNAL_SERVER_ERROR, "internal_error", "Something went wrong"
    )


async def _domain_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, DomainError)  # noqa: S101
    # Subclasses (e.g. `UsernameTakenError`) share the status of the closest mapped base class.
    status_code = next(
        (_DOMAIN_STATUS[cls] for cls in type(exc).__mro__ if cls in _DOMAIN_STATUS),
        status.HTTP_400_BAD_REQUEST,
    )
    return _error(request, status_code, exc.code, exc.message)


async def _http_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, HTTPException)  # noqa: S101
    code = _HTTP_CODES.get(exc.status_code, "http_error")
    return _error(request, exc.status_code, code, str(exc.detail))


async def _validation_error(request: Request, exc: Exception) -> JSONResponse:
    assert isinstance(exc, RequestValidationError)  # noqa: S101
    errors = exc.errors()
    message = "; ".join(
        f"{'.'.join(str(p) for p in err.get('loc', ()))}: {err.get('msg', '')}" for err in errors
    )
    return _error(request, status.HTTP_422_UNPROCESSABLE_CONTENT, "validation_error", message)


def register_exception_handlers(app: FastAPI) -> None:
    app.add_exception_handler(DomainError, _domain_error)
    app.add_exception_handler(HTTPException, _http_error)
    app.add_exception_handler(RequestValidationError, _validation_error)
