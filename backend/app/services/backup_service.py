"""Full-instance backup/restore (036_Backup_Restore) — a single zip
archive bundling the live SQLite database and every file under the
sandboxed file manager root (035_File_Manager, if configured), so a
self-hoster can move instances or recover from failure without any
paid backup service.

Deliberately excluded from the archive (see the feature doc's own
"Precondition check" for the full data-source inventory):
- `SECRET_ENCRYPTION_KEY` — an env-only credential; bundling it
  alongside the database it decrypts would defeat its own purpose.
  The `secrets` table's ciphertext is still included (it's just part
  of the database file), but is only useful again on a restore target
  that already has the *same* key configured — a real, documented
  restore caveat, not a bug.
- `PHOTO_FRAME_DIRECTORY` — the operator's own existing photo library,
  not app-managed content this app created (same reasoning
  `file_manager_root` vs. `photo_frame_directory` already established
  in `app/core/config.py`).

## Why SQLite's own backup API, not a raw file copy

`sqlite3.Connection.backup()` performs SQLite's own *online* backup —
safe to call against a database another connection (this same process's
SQLAlchemy engine) has open, unlike copying the file's bytes directly,
which risks a torn/inconsistent read if a write is in progress
mid-copy. Used in both directions this service needs it: snapshotting
the live database for `create_backup()`, and writing a validated
backup's database into the live path for `restore_backup()`.

## Restore safety: validate everything before touching live state

`restore_backup()` reads and validates the *entire* archive (manifest,
database file, file-manager tree) into a temporary directory first —
nothing about the running app's own database file or file-manager
sandbox is touched until every check has passed. A malformed or
corrupt archive therefore fails cleanly, leaving the live instance
exactly as it was; the only point of no return is the final
`_copy_sqlite_database`/`_replace_files` calls, both of which run only
after validation succeeds.
"""

import io
import json
import logging
import shutil
import sqlite3
import tempfile
import zipfile
from collections.abc import Callable
from dataclasses import asdict
from datetime import UTC, datetime
from importlib.metadata import version as _package_version
from pathlib import Path, PurePosixPath
from typing import Any

import app.db.models  # noqa: F401 — ensures Base.metadata.tables is fully populated below
from app.db.base import Base
from app.db.session import sqlite_db_path
from app.domain.backup import (
    BACKUP_FORMAT_VERSION,
    BackupError,
    BackupManifest,
    InvalidBackupArchive,
    RestoreError,
    UnsupportedBackupFormat,
)

logger = logging.getLogger(__name__)

_CORE_PACKAGE = "digital-chintu-backend"
_MANIFEST_FILENAME = "manifest.json"
_DATABASE_FILENAME = "database.sqlite"
_FILES_PREFIX = "files/"


def _manifest_to_dict(manifest: BackupManifest) -> dict[str, object]:
    data = asdict(manifest)
    data["created_at"] = manifest.created_at.isoformat()
    return data


def _manifest_from_dict(data: dict[str, Any]) -> BackupManifest:
    # `data` is untrusted, freshly-parsed JSON (Any, honestly — not a
    # validated shape yet), so every field is explicitly coerced; a
    # malformed value raises KeyError/ValueError/TypeError, caught by
    # this function's own caller and turned into InvalidBackupArchive.
    return BackupManifest(
        format_version=int(data["format_version"]),
        created_at=datetime.fromisoformat(str(data["created_at"])),
        app_version=str(data["app_version"]),
        alembic_revision=(
            str(data["alembic_revision"]) if data.get("alembic_revision") is not None else None
        ),
        table_counts={str(k): int(v) for k, v in dict(data["table_counts"]).items()},
        file_count=int(data["file_count"]),
    )


class BackupService:
    def __init__(
        self,
        *,
        database_url: str,
        file_manager_root: Path | None,
        dispose_engine: Callable[[], None],
    ) -> None:
        self._database_url = database_url
        self._file_manager_root = file_manager_root
        self._dispose_engine = dispose_engine

    def create_backup(self) -> bytes:
        db_path = sqlite_db_path(self._database_url)
        if db_path is None or not db_path.is_file():
            raise BackupError("No SQLite database file found to back up.")

        with tempfile.TemporaryDirectory() as tmpdir:
            snapshot_path = Path(tmpdir) / "snapshot.sqlite"
            self._copy_sqlite_database(db_path, snapshot_path)
            db_bytes = snapshot_path.read_bytes()
            alembic_revision = self._read_alembic_revision(snapshot_path)
            table_counts = self._count_rows(snapshot_path)

        buffer = io.BytesIO()
        with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.writestr(_DATABASE_FILENAME, db_bytes)
            file_count = self._add_files(archive) if self._file_manager_root else 0
            manifest = BackupManifest(
                format_version=BACKUP_FORMAT_VERSION,
                created_at=datetime.now(UTC),
                app_version=_package_version(_CORE_PACKAGE),
                alembic_revision=alembic_revision,
                table_counts=table_counts,
                file_count=file_count,
            )
            archive.writestr(
                _MANIFEST_FILENAME, json.dumps(_manifest_to_dict(manifest), indent=2)
            )

        return buffer.getvalue()

    def restore_backup(self, archive_bytes: bytes) -> BackupManifest:
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_root = Path(tmpdir)

            try:
                archive = zipfile.ZipFile(io.BytesIO(archive_bytes))
            except zipfile.BadZipFile as exc:
                raise InvalidBackupArchive("Not a valid zip archive.") from exc

            extracted_files_dir = tmp_root / "files"
            with archive:
                manifest = self._read_and_validate_manifest(archive)

                try:
                    db_member = archive.read(_DATABASE_FILENAME)
                except KeyError as exc:
                    raise InvalidBackupArchive(
                        f"Archive is missing {_DATABASE_FILENAME}."
                    ) from exc

                extracted_db_path = tmp_root / _DATABASE_FILENAME
                extracted_db_path.write_bytes(db_member)
                self._validate_sqlite_file(extracted_db_path)

                file_member_names = [
                    name
                    for name in archive.namelist()
                    if name.startswith(_FILES_PREFIX) and not name.endswith("/")
                ]
                if file_member_names:
                    self._safe_extract_files(archive, file_member_names, extracted_files_dir)

            # Everything above only ever touched the temporary directory —
            # only now, after the archive has been fully validated, do we
            # touch anything the running app actually depends on.
            db_path = sqlite_db_path(self._database_url)
            if db_path is None:
                raise RestoreError("DATABASE_URL isn't a SQLite URL; cannot restore.")

            self._dispose_engine()
            try:
                self._copy_sqlite_database(extracted_db_path, db_path)
            finally:
                self._dispose_engine()

            if self._file_manager_root is not None and extracted_files_dir.is_dir():
                self._replace_files(extracted_files_dir)

        return manifest

    # --- create_backup helpers ----------------------------------------

    @staticmethod
    def _copy_sqlite_database(source_path: Path, dest_path: Path) -> None:
        dest_path.parent.mkdir(parents=True, exist_ok=True)
        source_conn = sqlite3.connect(str(source_path))
        try:
            dest_conn = sqlite3.connect(str(dest_path))
            try:
                source_conn.backup(dest_conn)
            finally:
                dest_conn.close()
        finally:
            source_conn.close()

    @staticmethod
    def _read_alembic_revision(db_path: Path) -> str | None:
        conn = sqlite3.connect(str(db_path))
        try:
            cursor = conn.execute("SELECT version_num FROM alembic_version LIMIT 1")
            row = cursor.fetchone()
            return str(row[0]) if row else None
        except sqlite3.Error:
            return None
        finally:
            conn.close()

    @staticmethod
    def _count_rows(db_path: Path) -> dict[str, int]:
        counts: dict[str, int] = {}
        conn = sqlite3.connect(str(db_path))
        try:
            for table_name in Base.metadata.tables:
                try:
                    # table_name comes from this app's own SQLAlchemy
                    # model registry, never caller input — safe to
                    # interpolate directly, the same trust level as any
                    # other code-defined identifier in this app.
                    cursor = conn.execute(f"SELECT COUNT(*) FROM {table_name}")
                    counts[table_name] = int(cursor.fetchone()[0])
                except sqlite3.Error:
                    continue
        finally:
            conn.close()
        return counts

    def _add_files(self, archive: zipfile.ZipFile) -> int:
        root = self._file_manager_root
        if root is None or not root.is_dir():
            return 0
        count = 0
        for path in sorted(root.rglob("*")):
            if path.is_symlink() or not path.is_file():
                continue
            relative = path.relative_to(root).as_posix()
            archive.write(path, f"{_FILES_PREFIX}{relative}")
            count += 1
        return count

    # --- restore_backup helpers -----------------------------------------

    @staticmethod
    def _read_and_validate_manifest(archive: zipfile.ZipFile) -> BackupManifest:
        try:
            raw = archive.read(_MANIFEST_FILENAME)
        except KeyError as exc:
            raise InvalidBackupArchive(f"Archive is missing {_MANIFEST_FILENAME}.") from exc
        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise InvalidBackupArchive("manifest.json is not valid JSON.") from exc
        try:
            manifest = _manifest_from_dict(data)
        except (KeyError, ValueError, TypeError) as exc:
            raise InvalidBackupArchive(f"manifest.json is malformed: {exc}") from exc
        if manifest.format_version != BACKUP_FORMAT_VERSION:
            raise UnsupportedBackupFormat(
                f"Backup format version {manifest.format_version} is not supported by "
                f"this version of Digital Chintu (expects {BACKUP_FORMAT_VERSION})."
            )
        return manifest

    @staticmethod
    def _validate_sqlite_file(path: Path) -> None:
        try:
            conn = sqlite3.connect(str(path))
            try:
                cursor = conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='table' AND name='settings'"
                )
                row = cursor.fetchone()
            finally:
                conn.close()
        except sqlite3.Error as exc:
            raise InvalidBackupArchive(f"Backup database is not valid: {exc}") from exc
        if row is None:
            raise InvalidBackupArchive(
                "Backup database doesn't look like a Digital Chintu database "
                "(no 'settings' table)."
            )

    @staticmethod
    def _safe_extract_files(
        archive: zipfile.ZipFile, member_names: list[str], dest_dir: Path
    ) -> None:
        dest_dir.mkdir(parents=True, exist_ok=True)
        resolved_dest = dest_dir.resolve()
        for name in member_names:
            relative = name[len(_FILES_PREFIX) :].replace("\\", "/")
            if not relative or PurePosixPath(relative).is_absolute():
                raise InvalidBackupArchive(f"Archive contains an unsafe path: {name}")
            target = dest_dir / relative
            try:
                resolved_target = target.resolve()
                resolved_target.relative_to(resolved_dest)
            except ValueError as exc:
                # Zip-slip: a crafted member path (e.g. "../../etc/passwd")
                # would otherwise resolve outside dest_dir — same class of
                # attack app/core/files/local_directory_provider.py's own
                # `_safe_join` defends against for ordinary API requests.
                raise InvalidBackupArchive(f"Archive contains an unsafe path: {name}") from exc
            resolved_target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(name) as source, resolved_target.open("wb") as handle:
                shutil.copyfileobj(source, handle)

    def _replace_files(self, extracted_files_dir: Path) -> None:
        root = self._file_manager_root
        if root is None:
            return
        root.mkdir(parents=True, exist_ok=True)
        for existing in root.iterdir():
            if existing.is_symlink():
                existing.unlink()
            elif existing.is_dir():
                shutil.rmtree(existing)
            else:
                existing.unlink()
        for item in extracted_files_dir.iterdir():
            destination = root / item.name
            if item.is_dir():
                shutil.copytree(item, destination)
            else:
                shutil.copy2(item, destination)
