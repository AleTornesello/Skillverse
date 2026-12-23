"""Logs one line per request, in place of the server's access log.

It holds the route's template (`/api/v1/skills/{item_id}`), never the address requested: paths and
query strings may hold search terms, sign-in codes and names. The visitor's IP address and browser
are left out too.
"""

import logging
import time

from fastapi.routing import iter_route_contexts
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.api.errors import internal_error
from app.api.router import API_PREFIX

logger = logging.getLogger(__name__)

# Health checks and the web app's own files: logged at DEBUG unless they fail.
_QUIET_ROUTES = frozenset({f"{API_PREFIX}/health", "/{full_path:path}"})


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self._app = app
        # Keyed by the route's `id()`, as routes are not hashable; they live as long as the app.
        self._templates: dict[int, str | None] = {}

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self._app(scope, receive, send)
            return

        started = time.perf_counter()
        status_code: int | None = None

        async def send_and_note_status(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = message["status"]
            await send(message)

        try:
            await self._app(scope, receive, send_and_note_status)
        except Exception:
            # Answered here instead of raised further: the server, or the hosting platform, would
            # log the exception again with its message, which may quote personal data.
            logger.exception("request failed", extra=self._details(scope, 500, started))
            if status_code is not None:
                # Too late for an error answer: the server has to cut the connection.
                raise
            await internal_error()(scope, receive, send)
            return

        if status_code is None:
            return  # The visitor left before the answer.
        details = self._details(scope, status_code, started)
        if status_code >= 500:
            level = logging.ERROR
        elif status_code < 400 and details["route"] in _QUIET_ROUTES:
            level = logging.DEBUG
        else:
            level = logging.INFO
        logger.log(level, "request completed", extra=details)

    def _details(self, scope: Scope, status_code: int, started: float) -> dict[str, object]:
        details: dict[str, object] = {
            "method": scope["method"],
            # `None` when no route matches: the path itself is the visitor's input.
            "route": self._template(scope),
            "status": status_code,
            "duration_ms": round((time.perf_counter() - started) * 1000),
        }
        error_code = scope.get("state", {}).get("error_code")
        if error_code is not None:
            details["error_code"] = error_code
        return details

    def _template(self, scope: Scope) -> str | None:
        """The route's path with the prefixes of the routers it was included through, which the
        route itself does not know."""
        route = scope.get("route")
        if route is None:
            return None
        if id(route) not in self._templates:
            self._templates = {
                id(context.original_route): context.path
                for context in iter_route_contexts(scope["app"].routes)
            }
        return self._templates.get(id(route))
