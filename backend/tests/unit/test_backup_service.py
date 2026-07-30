"""Unit tests for BackupService (036_Backup_Restore) — exercised directly
against tmp_path-based SQLite files and file-manager directories, never
the real DATABASE_URL/FILE_MANAGER_ROOT. See tests/conftest.py's own
make_test_client docstring: BackupService bypasses the get_db dependency
entirely (raw sqlite3 connections against a literal file path), so no
test in this module may construct one against anything but an isolated
tmp_path.
"""

import io
import sqlite3
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.models import SettingModel
from app.domain.backup import (
    BACKUP_FORMAT_VERSION,
    BackupError,
    InvalidBackupArchive,
    UnsupportedBackupFormat,
)
from app.services.backup_service import BackupService


def _seed_database(db_path: Path, *, with_alembic_version: str | None = "0010") -> None:
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        session.add(SettingModel(key="app_name", value="Digital Chintu"))
        session.commit()
    if with_alembic_version is not None:
        conn = sqlite3.connect(str(db_path))
        conn.execute("CREATE TABLE alembic_version (version_num VARCHAR(32) NOT NULL)")
        conn.execute("INSERT INTO alembic_version VALUES (?)", (with_alembic_version,))
        conn.commit()
        conn.close()
    engine.dispose()


def _make_service(
    tmp_path: Path, *, with_files: bool = True, dispose_calls: list[None] | None = None
) -> BackupService:
    db_path = tmp_path / "chintu.db"
    _seed_database(db_path)
    files_root = tmp_path / "files"
    if with_files:
        files_root.mkdir()
        (files_root / "hello.txt").write_text("hello")
        (files_root / "nested").mkdir()
        (files_root / "nested" / "deep.txt").write_text("deep")

    def dispose() -> None:
        if dispose_calls is not None:
            dispose_calls.append(None)

    return BackupService(
        database_url=f"sqlite:///{db_path.as_posix()}",
        file_manager_root=files_root,
        dispose_engine=dispose,
    )


# --- create_backup ---------------------------------------------------------


def test_create_backup_produces_a_zip_with_manifest_database_and_files(tmp_path: Path) -> None:
    service = _make_service(tmp_path)

    archive_bytes = service.create_backup()

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        names = set(archive.namelist())
        assert "manifest.json" in names
        assert "database.sqlite" in names
        assert "files/hello.txt" in names
        assert "files/nested/deep.txt" in names


def test_create_backup_manifest_reports_correct_format_version_and_counts(tmp_path: Path) -> None:
    service = _make_service(tmp_path)

    archive_bytes = service.create_backup()

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        import json

        manifest = json.loads(archive.read("manifest.json"))
    assert manifest["format_version"] == BACKUP_FORMAT_VERSION
    assert manifest["alembic_revision"] == "0010"
    assert manifest["table_counts"]["settings"] == 1
    assert manifest["file_count"] == 2


def test_create_backup_without_a_configured_file_manager_root_omits_files(tmp_path: Path) -> None:
    db_path = tmp_path / "chintu.db"
    _seed_database(db_path)
    service = BackupService(
        database_url=f"sqlite:///{db_path.as_posix()}",
        file_manager_root=None,
        dispose_engine=lambda: None,
    )

    archive_bytes = service.create_backup()

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        assert not any(name.startswith("files/") for name in archive.namelist())


def test_create_backup_raises_when_no_database_file_exists(tmp_path: Path) -> None:
    service = BackupService(
        database_url=f"sqlite:///{(tmp_path / 'missing.db').as_posix()}",
        file_manager_root=None,
        dispose_engine=lambda: None,
    )

    with pytest.raises(BackupError):
        service.create_backup()


def test_create_backup_reports_none_alembic_revision_when_table_is_absent(tmp_path: Path) -> None:
    db_path = tmp_path / "chintu.db"
    _seed_database(db_path, with_alembic_version=None)
    service = BackupService(
        database_url=f"sqlite:///{db_path.as_posix()}",
        file_manager_root=None,
        dispose_engine=lambda: None,
    )

    archive_bytes = service.create_backup()

    with zipfile.ZipFile(io.BytesIO(archive_bytes)) as archive:
        import json

        manifest = json.loads(archive.read("manifest.json"))
    assert manifest["alembic_revision"] is None


# --- restore_backup: round trip --------------------------------------------


def test_restore_backup_round_trip_restores_original_database_and_files(tmp_path: Path) -> None:
    dispose_calls: list[None] = []
    service = _make_service(tmp_path, dispose_calls=dispose_calls)
    archive_bytes = service.create_backup()

    # Mutate live state after the backup was taken.
    db_path = tmp_path / "chintu.db"
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO settings (key, value, updated_at) VALUES ('extra', 'x', '2026-01-01')"
    )
    conn.commit()
    conn.close()
    files_root = tmp_path / "files"
    (files_root / "hello.txt").unlink()
    (files_root / "new_file.txt").write_text("should be removed by restore")

    manifest = service.restore_backup(archive_bytes)

    assert manifest.table_counts["settings"] == 1
    conn = sqlite3.connect(str(db_path))
    rows = conn.execute("SELECT key FROM settings").fetchall()
    conn.close()
    assert [r[0] for r in rows] == ["app_name"]
    assert (files_root / "hello.txt").is_file()
    assert (files_root / "nested" / "deep.txt").is_file()
    assert not (files_root / "new_file.txt").exists()
    # dispose_engine is called around the live-DB overwrite so any open
    # SQLAlchemy connection pool releases its file handle first.
    assert len(dispose_calls) == 2


def test_restore_backup_without_a_configured_file_manager_root_only_restores_the_database(
    tmp_path: Path,
) -> None:
    db_path = tmp_path / "chintu.db"
    _seed_database(db_path)
    service = BackupService(
        database_url=f"sqlite:///{db_path.as_posix()}",
        file_manager_root=None,
        dispose_engine=lambda: None,
    )
    archive_bytes = service.create_backup()

    manifest = service.restore_backup(archive_bytes)

    assert manifest.table_counts["settings"] == 1


# --- restore_backup: validation failures -----------------------------------


def test_restore_backup_rejects_a_non_zip_payload(tmp_path: Path) -> None:
    service = _make_service(tmp_path)

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(b"not a zip file at all")


def test_restore_backup_rejects_an_archive_missing_the_manifest(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("database.sqlite", b"irrelevant")

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(buffer.getvalue())


def test_restore_backup_rejects_malformed_manifest_json(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("manifest.json", "{not valid json")
        archive.writestr("database.sqlite", b"irrelevant")

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(buffer.getvalue())


def test_restore_backup_rejects_an_unsupported_format_version(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr(
            "manifest.json",
            _manifest_json(format_version=BACKUP_FORMAT_VERSION + 1),
        )
        archive.writestr("database.sqlite", b"irrelevant")

    with pytest.raises(UnsupportedBackupFormat):
        service.restore_backup(buffer.getvalue())


def test_restore_backup_rejects_an_archive_missing_the_database_file(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("manifest.json", _manifest_json())

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(buffer.getvalue())


def test_restore_backup_rejects_a_database_file_without_a_settings_table(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    not_chintu_db = tmp_path / "not_chintu.db"
    conn = sqlite3.connect(str(not_chintu_db))
    conn.execute("CREATE TABLE something_else (id INTEGER)")
    conn.commit()
    conn.close()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("manifest.json", _manifest_json())
        archive.write(not_chintu_db, "database.sqlite")

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(buffer.getvalue())


def test_restore_backup_rejects_a_corrupt_database_file(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("manifest.json", _manifest_json())
        archive.writestr("database.sqlite", b"this is not a sqlite file")

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(buffer.getvalue())


def test_restore_backup_rejects_a_zip_slip_file_member_path(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    db_path = tmp_path / "chintu.db"
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("manifest.json", _manifest_json())
        archive.write(db_path, "database.sqlite")
        archive.writestr("files/../../escaped.txt", "pwned")

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(buffer.getvalue())


def test_a_failed_restore_leaves_the_live_database_untouched(tmp_path: Path) -> None:
    service = _make_service(tmp_path)
    db_path = tmp_path / "chintu.db"
    original_bytes = db_path.read_bytes()
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        archive.writestr("manifest.json", "{not valid json")

    with pytest.raises(InvalidBackupArchive):
        service.restore_backup(buffer.getvalue())

    assert db_path.read_bytes() == original_bytes


def _manifest_json(*, format_version: int = BACKUP_FORMAT_VERSION) -> str:
    import json

    return json.dumps(
        {
            "format_version": format_version,
            "created_at": "2026-01-01T00:00:00+00:00",
            "app_version": "0.1.0",
            "alembic_revision": "0010",
            "table_counts": {"settings": 1},
            "file_count": 0,
        }
    )
