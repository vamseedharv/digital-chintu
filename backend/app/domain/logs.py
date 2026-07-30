"""Domain-level concepts for the logging subsystem (043_Logging) —
framework-independent, no filesystem or `logging` module coupling beyond
parsing the plain-text format `app/core/logging.py`'s `configure_logging()`
actually writes. See docs/features/043_Logging.md.
"""

import re
from dataclasses import dataclass

VALID_LOG_LEVELS = frozenset({"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"})


class InvalidLogLevel(ValueError):
    def __init__(self, value: str) -> None:
        super().__init__(
            f"Invalid log level: {value!r}. Must be one of {sorted(VALID_LOG_LEVELS)}."
        )
        self.value = value


def validate_log_level(value: str) -> str:
    normalized = value.strip().upper()
    if normalized not in VALID_LOG_LEVELS:
        raise InvalidLogLevel(value)
    return normalized


@dataclass(frozen=True)
class LogEntry:
    """One parsed line (or multi-line record, e.g. `logger.exception()`'s
    traceback) from `backend.log`. `timestamp` is the raw formatted string
    exactly as `core/logging.py`'s formatter wrote it (UTC, see that
    module's own docstring for why — unlike wall-clock-local `018_Alarms`,
    log timestamps follow this app's more common UTC convention).
    `request_id` is `"-"` for any log line emitted outside an HTTP request
    (see `app/core/request_logging.py`)."""

    timestamp: str
    level: str
    logger_name: str
    request_id: str
    message: str


# Mirrors app/core/logging.py's _LOG_FORMAT:
# "%(asctime)s | %(levelname)-8s | %(name)s | [%(request_id)s] | %(message)s"
# `\s*` around each `|` absorbs %(levelname)-8s's left-justify padding
# rather than hardcoding exact spacing, so a format tweak (e.g. widening a
# column) doesn't silently break parsing.
_LOG_LINE_RE = re.compile(
    r"^(?P<timestamp>\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2})\s*\|\s*"
    r"(?P<level>\S+)\s*\|\s*"
    r"(?P<logger_name>\S+)\s*\|\s*"
    r"\[(?P<request_id>[^\]]*)\]\s*\|\s*"
    r"(?P<message>.*)$"
)


def parse_log_lines(content: str) -> list[LogEntry]:
    """Parses the raw contents of a `backend.log`-format file into
    entries. A line that doesn't match the format (e.g. a traceback line
    from `logger.exception()`, which spans several raw lines) is treated
    as a continuation of the previous entry's message, not a malformed
    record — this is the same shape `tail`/`less` present a multi-line
    log record in, and avoids either dropping traceback context or
    misparsing it as a bogus new entry."""
    entries: list[LogEntry] = []
    for line in content.splitlines():
        match = _LOG_LINE_RE.match(line)
        if match is None:
            if entries and line:
                last = entries[-1]
                entries[-1] = LogEntry(
                    timestamp=last.timestamp,
                    level=last.level,
                    logger_name=last.logger_name,
                    request_id=last.request_id,
                    message=f"{last.message}\n{line}",
                )
            continue
        entries.append(
            LogEntry(
                timestamp=match.group("timestamp"),
                level=match.group("level"),
                logger_name=match.group("logger_name"),
                request_id=match.group("request_id"),
                message=match.group("message"),
            )
        )
    return entries
