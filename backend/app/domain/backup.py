"""Domain-level concepts for full-instance backup/restore
(036_Backup_Restore) — framework-independent, no zipfile/sqlite3/FastAPI
coupling of its own (those live in `app/services/backup_service.py`,
since this feature has no meaningful provider abstraction to isolate —
it always reads/writes this app's own SQLite file and file-manager
sandbox, never a third-party API — see the feature doc's own "Backend
Design" for the full reasoning).
"""

from dataclasses import dataclass
from datetime import datetime

# Bumped whenever the *archive's own layout* (manifest shape, member
# names) changes in a way that would break an older restore
# implementation reading a newer archive, or vice versa — independent of
# the DB *schema* version, which `BackupManifest.alembic_revision` tracks
# separately. See the feature doc's own "Versioned backup format".
BACKUP_FORMAT_VERSION = 1


@dataclass(frozen=True)
class BackupManifest:
    format_version: int
    created_at: datetime
    app_version: str
    # The restored database's own Alembic head at backup time — purely
    # informational/diagnostic (never enforced against the running app's
    # own expected head), so a restore followed by a stale schema is a
    # visible, explainable state ("run `alembic upgrade head`"), not a
    # silent surprise. `None` only if the source database predates
    # Alembic entirely, which no real deployment does today.
    alembic_revision: str | None
    table_counts: dict[str, int]
    file_count: int


class BackupError(Exception):
    """Raised when creating a backup archive fails."""


class RestoreError(Exception):
    """Base class for a restore failing before or during import.
    Always fails soft relative to the running app — see
    `BackupService.restore_backup`'s own docstring for the guarantee
    that a failed restore never partially overwrites the live database
    or file sandbox."""


class UnsupportedBackupFormat(RestoreError):
    """The archive's own `format_version` isn't one this running app
    knows how to restore."""


class InvalidBackupArchive(RestoreError):
    """Not a valid Digital Chintu backup archive — missing
    `manifest.json`, a corrupt/unparseable database file, an unsafe
    member path, or a malformed zip."""
