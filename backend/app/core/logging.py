"""Structured logging setup: console output plus a rotating log file
(043_Logging extends this — originally just `configure_logging()` itself,
now also a request-id filter every log line picks up automatically, see
`app/core/request_logging.py`'s `RequestLoggingMiddleware`).
"""

import logging
import time
from contextvars import ContextVar
from logging.handlers import RotatingFileHandler
from pathlib import Path

from app.core.config import get_settings

# "-" outside any HTTP request (a scheduler job, a startup/shutdown log
# line, a plugin loading at import time, etc.) — set for the duration of
# a request by RequestLoggingMiddleware, so every log line emitted while
# handling it (from any module, at any layer) carries the same id without
# that module needing to know about requests at all.
request_id_var: ContextVar[str] = ContextVar("request_id", default="-")

# Deliberately UTC (`formatter.converter = time.gmtime` below), matching
# this app's more common DB-timestamp convention (reminders/notifications/
# users, all UTC) rather than local wall-clock time — unlike 018_Alarms's
# own deliberate choice to use local time for recurrence evaluation, a log
# timestamp has no DST-adjacent reasoning to it, so it follows the more
# common convention instead.
_LOG_FORMAT = "%(asctime)s | %(levelname)-8s | %(name)s | [%(request_id)s] | %(message)s"
_DATE_FORMAT = "%Y-%m-%d %H:%M:%S"


class _RequestIdFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        record.request_id = request_id_var.get()
        return True


def configure_logging() -> None:
    """Configure the root logger. Safe to call more than once (idempotent)."""
    settings = get_settings()
    log_dir = Path(settings.log_dir)
    log_dir.mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(fmt=_LOG_FORMAT, datefmt=_DATE_FORMAT)
    formatter.converter = time.gmtime
    request_id_filter = _RequestIdFilter()

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.addFilter(request_id_filter)

    file_handler = RotatingFileHandler(
        log_dir / "backend.log",
        maxBytes=settings.log_max_bytes,
        backupCount=settings.log_backup_count,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    file_handler.addFilter(request_id_filter)

    root_logger = logging.getLogger()
    root_logger.setLevel(settings.log_level.upper())
    root_logger.handlers.clear()
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
