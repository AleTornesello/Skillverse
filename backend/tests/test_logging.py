"""The log setup: JSON lines, quiet libraries, and no exception messages."""

import json
import logging
import sys
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.logging import JsonFormatter, configure_logging
from app.main import create_app

UVICORN_LOGGERS = ["uvicorn", "uvicorn.error", "uvicorn.access"]


@pytest.fixture(autouse=True)
def _restore_loggers() -> Iterator[None]:
    loggers = [logging.getLogger(name) for name in ["", "app", "migrations", *UVICORN_LOGGERS]]
    saved = [(log, log.handlers, log.level, log.propagate) for log in loggers]
    yield
    for log, handlers, level, propagate in saved:
        log.handlers, log.propagate = handlers, propagate
        log.setLevel(level)


def _record(error: BaseException | None = None) -> logging.LogRecord:
    exc_info = (type(error), error, error.__traceback__) if error else None
    return logging.LogRecord("app.x", logging.INFO, "x.py", 1, "hello", (), exc_info)


def test_formats_a_json_line_with_the_extra_fields() -> None:
    record = _record()
    record.count = 3
    record.color_message = "\x1b[36mhello"

    payload = json.loads(JsonFormatter().format(record))

    assert payload.pop("timestamp")
    assert payload == {"level": "INFO", "logger": "app.x", "message": "hello", "count": 3}


def test_exceptions_are_logged_with_their_cause_first() -> None:
    try:
        try:
            raise KeyError
        except KeyError as cause:
            raise ValueError from cause
    except ValueError as error:
        line = JsonFormatter().format(_record(error))

    trace = json.loads(line)["exc_info"]
    assert trace.index("builtins.KeyError") < trace.index("builtins.ValueError")
    assert "test_logging.py" in trace


def test_exception_values_never_reach_the_log() -> None:
    name = "".join(["gr", "ace"])
    try:
        raise ValueError(f"duplicate key: {name}")
    except ValueError as error:
        assert "grace" not in JsonFormatter().format(_record(error))


def test_an_exception_chain_that_loops_is_logged_once() -> None:
    first, second = ValueError(), KeyError()
    first.__cause__, second.__cause__ = second, first

    trace = json.loads(JsonFormatter().format(_record(first)))["exc_info"]

    assert trace.count("ValueError") == 1


@pytest.mark.parametrize("level", ["debug", "INFO"])
def test_libraries_log_only_warnings(level: str) -> None:
    configure_logging(level)

    assert logging.getLogger("app.services").isEnabledFor(logging.INFO)
    assert logging.getLogger("migrations.0001").isEnabledFor(logging.INFO)
    for name in ["httpx", "httpcore", "pymongo.command", *UVICORN_LOGGERS]:
        assert not logging.getLogger(name).isEnabledFor(logging.INFO)
        assert logging.getLogger(name).isEnabledFor(logging.WARNING)


def test_a_higher_level_applies_to_libraries_too() -> None:
    configure_logging("ERROR")

    assert not logging.getLogger("app").isEnabledFor(logging.WARNING)
    assert not logging.getLogger("httpx").isEnabledFor(logging.WARNING)


def test_uvicorn_logs_go_through_the_json_handler() -> None:
    for name in UVICORN_LOGGERS:
        log = logging.getLogger(name)
        log.handlers, log.propagate = [logging.StreamHandler(sys.stdout)], False

    configure_logging("INFO")

    for name in UVICORN_LOGGERS:
        assert logging.getLogger(name).handlers == []
        assert logging.getLogger(name).propagate
    [handler] = logging.getLogger().handlers
    assert isinstance(handler.formatter, JsonFormatter)


def test_startup_silences_the_access_log_set_up_after_the_import(settings: Settings) -> None:
    app = create_app(settings)
    access_log = logging.getLogger("uvicorn.access")
    access_log.handlers, access_log.propagate = [logging.StreamHandler(sys.stdout)], False
    access_log.setLevel(logging.INFO)

    with TestClient(app):
        assert access_log.handlers == []
        assert not access_log.isEnabledFor(logging.INFO)


def test_library_frames_are_left_out_except_the_last() -> None:
    try:
        TestClient(None)  # type: ignore[arg-type]
        TestClient.get(None, "/")  # type: ignore[arg-type]
    except Exception as error:
        trace = json.loads(JsonFormatter().format(_record(error)))["exc_info"]

    assert "test_logging.py" in trace
    assert trace.count("site-packages") == 1
