"""One log line per request, holding nothing that identifies the visitor."""

import json
import logging
from collections.abc import AsyncIterator

import pytest
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from starlette.types import Message, Receive, Scope, Send

from app.api.request_logging import RequestLoggingMiddleware
from app.core.config import Settings
from app.core.errors import NotFoundError, SourceUnavailableError
from app.core.logging import JsonFormatter
from app.main import create_app

LOGGER = "app.api.request_logging"


@pytest.fixture
def api(settings: Settings) -> TestClient:
    app = create_app(settings)

    @app.get("/api/v1/test/people/{name}")
    async def person(name: str) -> dict[str, str]:
        if name == "missing":
            raise NotFoundError(f"{name} not found")
        if name == "down":
            raise SourceUnavailableError("try later")
        if name == "crash":
            raise RuntimeError(f"cannot read {name}")
        return {"name": name}

    @app.get("/api/v1/test/broken-stream")
    async def broken_stream() -> StreamingResponse:
        async def body() -> AsyncIterator[bytes]:
            yield b"start"
            raise RuntimeError("cut")

        return StreamingResponse(body())

    app.state.db = object()  # Startup, which connects to MongoDB, does not run.
    return TestClient(app)


@pytest.fixture
def lines(caplog: pytest.LogCaptureFixture) -> pytest.LogCaptureFixture:
    caplog.set_level(logging.DEBUG, logger=LOGGER)
    return caplog


def _only(lines: pytest.LogCaptureFixture) -> tuple[logging.LogRecord, dict[str, object]]:
    [record] = [record for record in lines.records if record.name == LOGGER]
    return record, json.loads(JsonFormatter().format(record))


def test_logs_the_route_and_nothing_about_the_visitor(
    api: TestClient, lines: pytest.LogCaptureFixture
) -> None:
    api.get("/api/v1/test/people/ada?q=ada@example.com", headers={"User-Agent": "ada-phone"})

    record, line = _only(lines)
    assert record.levelno == logging.INFO
    assert isinstance(line.pop("duration_ms"), int)
    assert line.pop("timestamp")
    assert line == {
        "level": "INFO",
        "logger": LOGGER,
        "message": "request completed",
        "method": "GET",
        "route": "/api/v1/test/people/{name}",
        "status": 200,
    }


@pytest.mark.parametrize(
    ("name", "status", "code", "level"),
    [
        ("missing", 404, "not_found", logging.INFO),
        ("down", 503, "source_unavailable", logging.ERROR),
    ],
)
def test_logs_the_error_code(
    api: TestClient,
    lines: pytest.LogCaptureFixture,
    name: str,
    status: int,
    code: str,
    level: int,
) -> None:
    assert api.get(f"/api/v1/test/people/{name}").status_code == status

    record, line = _only(lines)
    assert (line["status"], line["error_code"], record.levelno) == (status, code, level)


def test_an_unknown_path_is_not_logged(api: TestClient, lines: pytest.LogCaptureFixture) -> None:
    api.get("/api/v1/ada")

    record, line = _only(lines)
    assert line["route"] is None
    assert "ada" not in JsonFormatter().format(record)


def test_routes_are_logged_with_the_prefix_of_their_router(
    api: TestClient, lines: pytest.LogCaptureFixture
) -> None:
    api.get("/api/v1/auth/oauth/google/callback?code=secret")

    _, line = _only(lines)
    assert line["route"] == "/api/v1/auth/oauth/{provider}/callback"


def test_health_checks_are_logged_at_debug(
    api: TestClient, lines: pytest.LogCaptureFixture
) -> None:
    api.get("/api/v1/health")

    assert _only(lines)[0].levelno == logging.DEBUG


def test_files_of_the_web_app_are_logged_at_debug(
    web_client: TestClient, lines: pytest.LogCaptureFixture
) -> None:
    web_client.get("/assets/app.js")

    assert _only(lines)[0].levelno == logging.DEBUG


def test_an_unexpected_error_answers_500_and_hides_its_message(
    api: TestClient, lines: pytest.LogCaptureFixture
) -> None:
    response = api.get("/api/v1/test/people/crash")

    assert response.status_code == 500
    assert response.json() == {
        "error": {"code": "internal_error", "message": "Something went wrong"}
    }
    record, line = _only(lines)
    assert (record.levelno, line["message"]) == (logging.ERROR, "request failed")
    assert (line["route"], line["status"]) == ("/api/v1/test/people/{name}", 500)
    assert str(line["exc_info"]).endswith("builtins.RuntimeError")
    assert "cannot read crash" not in JsonFormatter().format(record)


def test_an_error_after_the_answer_started_cuts_the_connection(
    api: TestClient, lines: pytest.LogCaptureFixture
) -> None:
    with pytest.raises(RuntimeError):
        api.get("/api/v1/test/broken-stream")

    assert _only(lines)[1]["message"] == "request failed"


async def test_a_visitor_who_leaves_before_the_answer_is_not_logged(
    lines: pytest.LogCaptureFixture,
) -> None:
    async def silent_app(scope: Scope, receive: Receive, send: Send) -> None:
        return None

    sent: list[Message] = []

    async def receive() -> Message:
        return {"type": "http.request"}

    async def send(message: Message) -> None:
        sent.append(message)

    scope: Scope = {"type": "http", "method": "GET", "path": "/api/v1/health", "headers": []}

    await RequestLoggingMiddleware(silent_app)(scope, receive, send)

    assert sent == []
    assert [r for r in lines.records if r.name == LOGGER] == []
