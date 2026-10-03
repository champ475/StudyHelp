"""Structured JSON logging (CLAUDE.md: "structured (JSON) logging
throughout") — an ops necessity and, alongside the `events` table, part of
the research artifact. This is process-level operational logging; the
`events` table (db/models/event.py) is the durable, query-oriented
research dataset. They're deliberately separate: this can be shipped to a
log aggregator and rotated/dropped, the event log never is.
"""

import logging
import sys
from typing import Any

import structlog

from studyhelp.config import get_settings

# Force UTF-8 on stdout/stderr at import time, not gated behind
# configure_logging() (only the ASGI app calls that — scripts that just
# import get_logger() never would). structlog's logger writes messages
# straight to sys.stdout via print(); on native Windows that stream's
# encoding follows the console's codepage (e.g. cp1252) unless
# reconfigured, and generated tutor content routinely contains characters
# (x, en-dashes, narrow no-break spaces) that codepage can't encode,
# crashing the logging call itself with UnicodeEncodeError - including
# inside a live request's dialogue turn, not just eval scripts. Linux
# containers (the actual deploy target) default to UTF-8 already, so this
# is a no-op there.
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="backslashreplace")


def configure_logging() -> None:
    settings = get_settings()
    level = logging.getLevelName(settings.log_level.upper())
    if not isinstance(level, int):
        level = logging.INFO

    logging.basicConfig(format="%(message)s", stream=sys.stdout, level=level)

    structlog.configure(
        processors=[
            structlog.contextvars.merge_contextvars,
            structlog.processors.add_log_level,
            structlog.processors.TimeStamper(fmt="iso"),
            structlog.processors.StackInfoRenderer(),
            structlog.processors.format_exc_info,
            structlog.processors.JSONRenderer(),
        ],
        wrapper_class=structlog.make_filtering_bound_logger(level),
        logger_factory=structlog.PrintLoggerFactory(),
        cache_logger_on_first_use=True,
    )


def get_logger(name: str) -> Any:
    return structlog.get_logger(name)
