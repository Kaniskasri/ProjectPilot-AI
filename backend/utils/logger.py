"""Centralized structured logging configuration.

ProjectPilot AI emits JSON-formatted log lines so that Amazon CloudWatch
Logs Insights can query fields (``event``, ``status``, ``duration_ms``,
etc.) without brittle regex parsing. Every module obtains its logger via
:func:`get_logger` instead of calling ``logging.getLogger`` directly, which
keeps formatting consistent across the FastAPI app and the Lambda handler.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any

_CONFIGURED = False

_RESERVED_LOG_RECORD_ATTRS = frozenset(
    logging.LogRecord(
        name="", level=0, pathname="", lineno=0, msg="", args=(), exc_info=None
    ).__dict__.keys()
) | {"message", "taskName"}


class JsonFormatter(logging.Formatter):
    """Render log records as single-line JSON objects.

    CloudWatch Logs stores each Lambda ``print``/logging call as one event,
    so keeping every record on one line (no pretty printing) makes each
    CloudWatch event a complete, independently parseable JSON document.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.fromtimestamp(
                record.created, tz=timezone.utc
            ).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }

        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)

        # Include any structured fields passed via `extra={...}`.
        for key, value in record.__dict__.items():
            if key not in _RESERVED_LOG_RECORD_ATTRS and not key.startswith("_"):
                try:
                    json.dumps(value)
                except (TypeError, ValueError):
                    value = str(value)
                payload[key] = value

        return json.dumps(payload, default=str)


def configure_logging(level: str = "INFO") -> None:
    """Configure the root logger exactly once per process.

    Safe to call multiple times (e.g. once from ``main.py`` and once from
    ``lambda_handler.py`` during a cold start) -- subsequent calls are
    no-ops so handlers are never duplicated.
    """

    global _CONFIGURED
    if _CONFIGURED:
        return

    root = logging.getLogger()
    root.setLevel(level.upper())

    handler = logging.StreamHandler(stream=sys.stdout)
    handler.setFormatter(JsonFormatter())

    root.handlers.clear()
    root.addHandler(handler)

    # Quiet noisy third-party loggers unless the app itself is in DEBUG.
    if level.upper() != "DEBUG":
        logging.getLogger("botocore").setLevel(logging.WARNING)
        logging.getLogger("boto3").setLevel(logging.WARNING)
        logging.getLogger("urllib3").setLevel(logging.WARNING)

    _CONFIGURED = True


def get_logger(name: str) -> logging.Logger:
    """Return a module-scoped logger, configuring the root logger on first use."""

    if not _CONFIGURED:
        configure_logging()
    return logging.getLogger(name)
