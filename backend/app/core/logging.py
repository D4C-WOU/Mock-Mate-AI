from __future__ import annotations

import contextvars
import json
import logging
import sys
from typing import Any

# Context variable carrying the request-scoped correlation ID.
correlation_id_var: contextvars.ContextVar[str | None] = contextvars.ContextVar(
    "correlation_id", default=None
)


def get_correlation_id() -> str | None:
    """Return the correlation ID for the current request context, or ``None``."""
    return correlation_id_var.get()


def set_correlation_id(value: str | None) -> None:
    """Set the correlation ID for the current request context."""
    correlation_id_var.set(value)


class JsonFormatter(logging.Formatter):
    """Emit structured JSON log records."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": self.formatTime(record, datefmt="%Y-%m-%dT%H:%M:%S%z"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        corr_id = correlation_id_var.get()
        if corr_id:
            payload["correlation_id"] = corr_id
        for attr in ("duration_ms", "status_code", "method", "path", "request_id"):
            value = getattr(record, attr, None)
            if value is not None:
                payload[attr] = value
        if record.exc_info:
            payload["exception"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def redact_headers(headers: dict[str, str]) -> dict[str, str]:
    """Return a copy of ``headers`` with sensitive values redacted.

    Never log raw Authorization, cookie, or API-key headers.
    """
    sensitive = {"authorization", "cookie", "x-api-key", "api-key"}
    redacted: dict[str, str] = {}
    for key, value in headers.items():
        if key.lower() in sensitive:
            redacted[key] = "[REDACTED]"
        else:
            redacted[key] = value
    return redacted


def configure_logging(level: str = "INFO") -> None:
    """Configure structured JSON application logging."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logging.basicConfig(
        level=getattr(logging, level.upper(), logging.INFO),
        handlers=[handler],
    )
