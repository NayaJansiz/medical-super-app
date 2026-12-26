"""Request numbers and logs that say what failed without saying about whom.

Every response carries an X-Request-ID header, and every log line written while
serving that request carries the same number.

Personal details stay out of the logs by leaving things out, not by searching
for them:
- a request is logged as its route ("/api/v1/doctors/{doctor_id}/slots"), never
  its real address, query, body, headers, user or client address
- an exception is logged as its type and where it happened, never its message:
  a database error message contains the values that were being saved

So a log message written in this app must never contain a value a person typed.
"""

import json
import logging
import sys
import time
import traceback
import uuid
from contextvars import ContextVar
from datetime import UTC, datetime
from types import TracebackType
from typing import Any

from fastapi import FastAPI
from starlette.datastructures import MutableHeaders
from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.config import is_hosted

REQUEST_ID_HEADER = "X-Request-ID"
MAX_FRAMES = 15
# The host calls /health every few seconds, and pages are plain files.
QUIET_ROUTES = frozenset({"/health", "/{full_path:path}"})

request_id: ContextVar[str | None] = ContextVar("request_id", default=None)
logger = logging.getLogger("app.request")


def _error_types(error: BaseException) -> list[str]:
    """The exception, then what caused it."""
    names: list[str] = []
    current: BaseException | None = error
    while current is not None and len(names) < 5:
        names.append(type(current).__name__)
        current = current.__cause__ or current.__context__
    return names


def _where(trace: TracebackType | None) -> list[str]:
    frames = traceback.extract_tb(trace)[-MAX_FRAMES:]
    return [f"{f.filename}:{f.lineno} {f.name}" for f in frames]


class JsonFormatter(logging.Formatter):
    """One JSON object per line, so the host's log search can filter on it."""

    def format(self, record: logging.LogRecord) -> str:
        line: dict[str, Any] = {
            "at": datetime.fromtimestamp(record.created, UTC).isoformat(),
            "level": record.levelname.lower(),
            "logger": record.name,
            "message": record.getMessage(),
        }
        if number := request_id.get():
            line["request_id"] = number
        line.update(getattr(record, "fields", {}))
        if record.exc_info and record.exc_info[1] is not None:
            line["error"] = _error_types(record.exc_info[1])
            line["where"] = _where(record.exc_info[2])
        return json.dumps(line, ensure_ascii=False)


class RequestLogMiddleware:
    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        # Always our own number: one sent by the caller could hold anything.
        number = uuid.uuid4().hex
        request_id.set(number)
        start = time.perf_counter()
        # Stays 500 if the app raises before it answers.
        status = 500

        async def send_with_id(message: Message) -> None:
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                MutableHeaders(scope=message)[REQUEST_ID_HEADER] = number
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        finally:
            route = getattr(scope.get("route"), "path", None)
            if status >= 400 or route not in QUIET_ROUTES:
                logger.log(
                    logging.ERROR if status >= 500 else logging.INFO,
                    "request",
                    extra={
                        "fields": {
                            "method": scope["method"],
                            "route": route or "(no such route)",
                            "status": status,
                            "ms": round((time.perf_counter() - start) * 1000),
                        }
                    },
                )


def configure_logging() -> None:
    """Send every logger, the server's own included, through JsonFormatter."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    root = logging.getLogger()
    root.handlers = [handler]
    root.setLevel(logging.INFO)
    # The server prints full exception messages unless it is redirected too.
    for name in ("uvicorn", "uvicorn.error"):
        server = logging.getLogger(name)
        server.handlers.clear()
        server.propagate = True
    # It logs full addresses with their query; "app.request" replaces it.
    logging.getLogger("uvicorn.access").disabled = True


def install_observability(app: FastAPI) -> None:
    """Call last, so that the middleware is the outermost one."""
    app.add_middleware(RequestLogMiddleware)
    # Local development keeps the normal, readable tracebacks.
    if is_hosted():
        configure_logging()
