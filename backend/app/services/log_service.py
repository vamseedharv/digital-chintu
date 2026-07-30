"""Business logic for the logging subsystem (043_Logging): reads/parses
the rotating log file `app/core/logging.py` writes, and lets an operator
adjust the running process's effective log level. See
docs/features/043_Logging.md.

Deliberately reads only the *current* `backend.log`, not any rotated
`.1`/`.2`/... backups — "view recent logs" doesn't need historical
browsing across rotation boundaries, and the current file alone already
holds up to `log_max_bytes` (5MB default) of the most recent activity.
`set_level()` is process-lifetime only, not persisted — same "in-memory,
restart reverts to the env default" posture as
`app/core/sessions.py`/`app/core/rate_limit.py`'s own state, not a new
exception to it.
"""

import logging
from pathlib import Path

from app.domain.logs import LogEntry, parse_log_lines, validate_log_level


class LogService:
    def __init__(self, log_file_path: Path) -> None:
        self._log_file_path = log_file_path

    def get_recent_entries(self, limit: int = 200, level: str | None = None) -> list[LogEntry]:
        """Newest first — an operator glancing at this panel cares most
        about what just happened, not what happened first today."""
        if not self._log_file_path.exists():
            return []
        content = self._log_file_path.read_text(encoding="utf-8", errors="replace")
        entries = parse_log_lines(content)
        if level is not None:
            normalized = validate_log_level(level)
            entries = [entry for entry in entries if entry.level == normalized]
        return list(reversed(entries[-limit:]))

    def get_level(self) -> str:
        return logging.getLevelName(logging.getLogger().getEffectiveLevel())

    def set_level(self, level: str) -> None:
        normalized = validate_log_level(level)
        logging.getLogger().setLevel(normalized)
