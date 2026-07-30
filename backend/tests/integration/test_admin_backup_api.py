"""Integration tests for the admin panel's backup/restore endpoints
(036_Backup_Restore) — GET /admin/backup and POST /admin/backup/restore.

CRITICAL: BackupService reads settings.database_url directly via raw
sqlite3 connections, bypassing the get_db dependency override that
tests/conftest.py's make_test_client() normally relies on for isolation.
tests/conftest.py's own make_test_client() already installs a default,
empty tmp_path-backed BackupService onto app.state for exactly this
reason (see its docstring) — but every test in this module that actually
exercises create_backup()/restore_backup() against real data must still
install its own isolated instance via _install_backup_service below,
mirroring test_admin_api.py's _install_admin_auth pattern. Never rely on
the bare `client` fixture's ambient service for anything beyond
confirming the auth gate itself.
"""

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.base import Base
from app.db.models import SettingModel
from app.services.admin_auth_service import AdminAuthService
from app.services.backup_service import BackupService


def _install_admin_auth(client: TestClient, password: str = "hunter2") -> None:
    client.app.state.admin_auth_service = AdminAuthService(  # type: ignore[attr-defined]
        password, session_ttl_seconds=3600
    )


def _login(client: TestClient, password: str = "hunter2") -> None:
    response = client.post("/api/v1/admin/auth/login", json={"password": password})
    assert response.status_code == 200


def _install_backup_service(client: TestClient, tmp_path: Path) -> tuple[Path, Path]:
    """Points app.state.backup_service at a fresh, isolated tmp_path
    database + files directory — never the real DATABASE_URL/
    FILE_MANAGER_ROOT. Seeds one real table row so create_backup() has
    something to report. Returns (db_path, files_root) for assertions."""
    db_path = tmp_path / "chintu.db"
    engine = create_engine(f"sqlite:///{db_path.as_posix()}")
    Base.metadata.create_all(bind=engine)
    with Session(engine) as session:
        session.add(SettingModel(key="app_name", value="Digital Chintu"))
        session.commit()
    engine.dispose()

    files_root = tmp_path / "files"
    files_root.mkdir()
    (files_root / "hello.txt").write_text("hello")

    client.app.state.backup_service = BackupService(  # type: ignore[attr-defined]
        database_url=f"sqlite:///{db_path.as_posix()}",
        file_manager_root=files_root,
        dispose_engine=lambda: None,
    )
    return db_path, files_root


# --- auth gating -------------------------------------------------------


def test_download_backup_returns_401_without_a_session(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.get("/api/v1/admin/backup")

    assert response.status_code == 401


def test_restore_backup_returns_401_without_a_session(client: TestClient) -> None:
    _install_admin_auth(client)

    response = client.post(
        "/api/v1/admin/backup/restore",
        files={"archive": ("backup.zip", b"irrelevant", "application/zip")},
    )

    assert response.status_code == 401


# --- download ------------------------------------------------------------


def test_download_backup_returns_a_zip_archive(client: TestClient, tmp_path: Path) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_backup_service(client, tmp_path)

    response = client.get("/api/v1/admin/backup")

    assert response.status_code == 200
    assert response.headers["content-type"] == "application/zip"
    assert "attachment; filename=" in response.headers["content-disposition"]
    assert response.content[:2] == b"PK"  # zip local-file-header magic bytes


def test_download_backup_returns_500_when_no_database_file_exists(
    client: TestClient, tmp_path: Path
) -> None:
    _install_admin_auth(client)
    _login(client)
    client.app.state.backup_service = BackupService(  # type: ignore[attr-defined]
        database_url=f"sqlite:///{(tmp_path / 'missing.db').as_posix()}",
        file_manager_root=None,
        dispose_engine=lambda: None,
    )

    response = client.get("/api/v1/admin/backup")

    assert response.status_code == 500


# --- restore: round trip --------------------------------------------------


def test_restore_backup_round_trip_via_the_real_http_api(
    client: TestClient, tmp_path: Path
) -> None:
    _install_admin_auth(client)
    _login(client)
    db_path, files_root = _install_backup_service(client, tmp_path)

    download = client.get("/api/v1/admin/backup")
    assert download.status_code == 200
    archive_bytes = download.content

    # Mutate live state after the backup was taken.
    conn = sqlite3.connect(str(db_path))
    conn.execute(
        "INSERT INTO settings (key, value, updated_at) VALUES ('extra', 'x', '2026-01-01')"
    )
    conn.commit()
    conn.close()
    (files_root / "hello.txt").unlink()
    (files_root / "new_file.txt").write_text("should be removed by restore")

    restore = client.post(
        "/api/v1/admin/backup/restore",
        files={"archive": ("backup.zip", archive_bytes, "application/zip")},
    )

    assert restore.status_code == 200
    body = restore.json()
    assert body["manifest"]["table_counts"]["settings"] == 1
    assert body["manifest"]["file_count"] == 1
    assert "restored_at" in body

    conn = sqlite3.connect(str(db_path))
    rows = conn.execute("SELECT key FROM settings").fetchall()
    conn.close()
    assert [r[0] for r in rows] == ["app_name"]
    assert (files_root / "hello.txt").is_file()
    assert not (files_root / "new_file.txt").exists()


# --- restore: validation failures -----------------------------------------


def test_restore_backup_returns_422_for_a_non_zip_upload(
    client: TestClient, tmp_path: Path
) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_backup_service(client, tmp_path)

    response = client.post(
        "/api/v1/admin/backup/restore",
        files={"archive": ("backup.zip", b"not a zip file", "application/zip")},
    )

    assert response.status_code == 422


def test_restore_backup_returns_413_when_the_archive_exceeds_the_size_limit(
    client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _install_admin_auth(client)
    _login(client)
    _install_backup_service(client, tmp_path)
    monkeypatch.setenv("BACKUP_MAX_ARCHIVE_BYTES", "10")
    get_settings.cache_clear()

    response = client.post(
        "/api/v1/admin/backup/restore",
        files={"archive": ("backup.zip", b"x" * 1000, "application/zip")},
    )

    assert response.status_code == 413


def test_openapi_schema_documents_the_backup_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/admin/backup"]
    assert "post" in paths["/api/v1/admin/backup/restore"]
