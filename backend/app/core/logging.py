"""Structured (JSON) logging setup based on the standard `logging` module.

Logs must hold no personal data, so that they need no handling under the GDPR (access and erasure
requests, retention periods). Never log usernames, user ids, emails, IP addresses, tokens, search
terms, or repository names and paths: a repository's owner is often a person. See the README.

The setup helps with what log calls do not control:

- libraries only log warnings and errors: their lower levels print the visitor's address
  (uvicorn), full URLs (httpx) and even whole database commands (pymongo);
- exceptions are logged without their message, which may quote stored data (e.g. the username in
  MongoDB's duplicate key error).
"""

import json
import logging
import traceback
from datetime import UTC, datetime
from typing import Any

# `color_message` is uvicorn's copy of the message with terminal colors.
_RESERVED_ATTRS = frozenset(logging.makeLogRecord({}).__dict__) | {
    "message",
    "asctime",
    "color_message",
}
# Loggers of our own code. Every other one belongs to a library.
_APP_LOGGERS = ("app", "migrations")
# Uvicorn gives its loggers their own plain-text handlers.
_UVICORN_LOGGERS = ("uvicorn", "uvicorn.error", "uvicorn.access")


def _format_frames(error: BaseException) -> str:
    """Where `error` was raised: our own frames and the last one, as the libraries' frames in
    between are many and say little."""
    frames = traceback.extract_tb(error.__traceback__)
    kept = [frame for frame in frames[:-1] if "site-packages" not in frame.filename]
    return "".join(traceback.format_list(kept + frames[-1:]))


def format_exception(error: BaseException) -> str:
    """The traceback of `error` and of the exceptions behind it, without their messages."""
    parts: list[str] = []
    seen: set[int] = set()
    current: BaseException | None = error
    while current is not None and id(current) not in seen:
        seen.add(id(current))
        kind = type(current)
        parts.append(f"{_format_frames(current)}{kind.__module__}.{kind.__qualname__}")
        if current.__cause__ is not None or current.__suppress_context__:
            current = current.__cause__
        else:
            current = current.__context__
    return "\n\nwhich led to:\n\n".join(reversed(parts))


class JsonFormatter(logging.Formatter):
    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(record.created, tz=UTC).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        extra = {k: v for k, v in record.__dict__.items() if k not in _RESERVED_ATTRS}
        payload.update(extra)
        if record.exc_info and record.exc_info[1] is not None:
            payload["exc_info"] = format_exception(record.exc_info[1])
        return json.dumps(payload, default=str)


def configure_logging(level: str) -> None:
    """Log our own code from `level` up, and libraries from `WARNING` up at the lowest."""
    handler = logging.StreamHandler()
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(level.upper())
    for name in _APP_LOGGERS:
        logging.getLogger(name).setLevel(root.level)
    root.setLevel(max(root.level, logging.WARNING))
    for name in _UVICORN_LOGGERS:
        logger = logging.getLogger(name)
        logger.handlers = []
        logger.propagate = True
        logger.setLevel(logging.NOTSET)
