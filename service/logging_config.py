"""Structured (JSON) application logging.

These are *operational* logs — request traces, warnings, timings. They are
deliberately kept separate from two other things:

  - **PHI.** Note text and Social Security Numbers are never logged here. The
    only place a reveal is recorded is the tamper-evident audit log.
  - **uvicorn's own logging.** This configures a single named logger (``spi``)
    with ``propagate = False``, so it neither inherits uvicorn's handlers nor
    feeds its records back into them. Importing this module cannot change how
    uvicorn formats its access or error logs.
"""

from __future__ import annotations

import json
import logging
import sys
from datetime import UTC, datetime

LOGGER_NAME = "spi"


class JsonFormatter(logging.Formatter):
    """Render each record as one JSON line.

    Structured fields travel in ``record.extra_fields`` (a dict), set by callers
    via ``logger.info("msg", extra={"extra_fields": {...}})``.
    """

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, object] = {
            "ts": datetime.now(UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        extra = getattr(record, "extra_fields", None)
        if isinstance(extra, dict):
            payload.update(extra)
        if record.exc_info:
            payload["exc"] = self.formatException(record.exc_info)
        return json.dumps(payload, default=str)


def configure_logging(level: int = logging.INFO) -> logging.Logger:
    """Set up and return the application logger. Idempotent."""
    logger = logging.getLogger(LOGGER_NAME)
    if logger.handlers:  # already configured (e.g. reload / repeated import)
        return logger
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(JsonFormatter())
    logger.addHandler(handler)
    logger.setLevel(level)
    logger.propagate = False
    return logger
