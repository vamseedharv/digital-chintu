"""Integration tests for the sandboxed File Manager (035_File_Manager).
See docs/features/035_File_Manager.md — flagged security-sensitive, so
path-traversal attack cases are exercised through the real HTTP layer
here (not just at the unit level in
tests/unit/test_local_directory_file_provider.py), proving the
defense actually holds end-to-end through FastAPI's own path/query
decoding.
"""

from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.core.files.local_directory_provider import LocalDirectoryFileProvider
from app.services.file_manager_service import FileManagerService

_TRAVERSAL_ATTACKS = [
    "../secret.txt",
    "../../secret.txt",
    "..%2Fsecret.txt",
    "..\\secret.txt",
]

_ABSOLUTE_ATTACKS = [
    "/etc/passwd",
    "C:\\Windows\\System32",
]


def _install_provider(
    client: TestClient,
    directory: Path,
    *,
    max_upload_bytes: int = 1024,
    max_list_entries: int = 1000,
) -> None:
    client.app.state.file_manager_service = FileManagerService(  # type: ignore[attr-defined]
        LocalDirectoryFileProvider(directory),
        max_upload_bytes=max_upload_bytes,
        max_list_entries=max_list_entries,
    )


def _write(directory: Path, name: str, content: bytes = b"hello") -> Path:
    file_path = directory / name
    file_path.write_bytes(content)
    return file_path


# --- status --------------------------------------------------------------


def test_status_reports_unavailable_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/files/status")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert isinstance(body["max_upload_bytes"], int)


def test_status_reports_available_once_a_directory_is_configured(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files/status")

    assert response.json()["available"] is True


# --- list --------------------------------------------------------------


def test_list_files_returns_503_when_not_configured(client: TestClient) -> None:
    response = client.get("/api/v1/files")

    assert response.status_code == 503


def test_list_files_returns_entries_from_a_real_directory(
    client: TestClient, tmp_path: Path
) -> None:
    _write(tmp_path, "a.txt")
    (tmp_path / "sub").mkdir()
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files")

    assert response.status_code == 200
    body = response.json()
    assert body["path"] == ""
    names = {entry["name"] for entry in body["entries"]}
    assert names == {"a.txt", "sub"}


def test_list_files_supports_a_subdirectory_query_param(client: TestClient, tmp_path: Path) -> None:
    (tmp_path / "sub").mkdir()
    _write(tmp_path / "sub", "nested.txt")
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files", params={"path": "sub"})

    assert response.status_code == 200
    assert [entry["path"] for entry in response.json()["entries"]] == ["sub/nested.txt"]


def test_list_files_returns_404_for_an_unknown_directory(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files", params={"path": "does-not-exist"})

    assert response.status_code == 404


def test_list_files_returns_404_for_a_traversal_attempt(client: TestClient, tmp_path: Path) -> None:
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    _write(other_dir, "secret.txt", content=b"outside")
    sandbox_dir = tmp_path / "sandbox"
    sandbox_dir.mkdir()
    _install_provider(client, sandbox_dir)

    response = client.get("/api/v1/files", params={"path": "../other"})

    assert response.status_code == 404


# --- upload --------------------------------------------------------------


def test_upload_returns_503_when_not_configured(client: TestClient) -> None:
    response = client.post(
        "/api/v1/files/upload", files={"file": ("a.txt", b"hello", "text/plain")}
    )

    assert response.status_code == 503


def test_upload_creates_a_new_file(client: TestClient, tmp_path: Path) -> None:
    _install_provider(client, tmp_path)

    response = client.post(
        "/api/v1/files/upload", files={"file": ("new.txt", b"hello world", "text/plain")}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["path"] == "new.txt"
    assert (tmp_path / "new.txt").read_bytes() == b"hello world"


def test_upload_targets_a_subdirectory_via_the_path_field(
    client: TestClient, tmp_path: Path
) -> None:
    (tmp_path / "sub").mkdir()
    _install_provider(client, tmp_path)

    response = client.post(
        "/api/v1/files/upload",
        data={"path": "sub"},
        files={"file": ("nested.txt", b"hi", "text/plain")},
    )

    assert response.status_code == 201
    assert response.json()["path"] == "sub/nested.txt"


def test_upload_returns_409_when_a_file_already_exists(client: TestClient, tmp_path: Path) -> None:
    _write(tmp_path, "dup.txt", content=b"original")
    _install_provider(client, tmp_path)

    response = client.post(
        "/api/v1/files/upload", files={"file": ("dup.txt", b"replacement", "text/plain")}
    )

    assert response.status_code == 409
    assert (tmp_path / "dup.txt").read_bytes() == b"original"


def test_upload_returns_404_when_the_target_directory_does_not_exist(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path)

    response = client.post(
        "/api/v1/files/upload",
        data={"path": "does-not-exist"},
        files={"file": ("new.txt", b"hi", "text/plain")},
    )

    assert response.status_code == 404


def test_upload_returns_413_when_content_exceeds_the_configured_limit(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path, max_upload_bytes=4)

    response = client.post(
        "/api/v1/files/upload", files={"file": ("big.txt", b"12345", "text/plain")}
    )

    assert response.status_code == 413
    assert not (tmp_path / "big.txt").exists()


@pytest.mark.parametrize("bad_filename", ["../evil.txt", "a/b.txt", "a\\b.txt", "..", "."])
def test_upload_returns_422_for_a_filename_injection_attempt(
    client: TestClient, tmp_path: Path, bad_filename: str
) -> None:
    _install_provider(client, tmp_path)

    response = client.post(
        "/api/v1/files/upload", files={"file": (bad_filename, b"pwned", "text/plain")}
    )

    assert response.status_code == 422


def test_upload_returns_422_when_no_filename_is_given(client: TestClient, tmp_path: Path) -> None:
    _install_provider(client, tmp_path)

    response = client.post("/api/v1/files/upload", files={"file": ("", b"hello", "text/plain")})

    assert response.status_code == 422


@pytest.mark.parametrize("attack_path", _TRAVERSAL_ATTACKS)
def test_upload_returns_404_when_the_target_directory_is_a_traversal_attempt(
    client: TestClient, tmp_path: Path, attack_path: str
) -> None:
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    sandbox_dir = tmp_path / "sandbox"
    sandbox_dir.mkdir()
    _install_provider(client, sandbox_dir)

    response = client.post(
        "/api/v1/files/upload",
        data={"path": attack_path},
        files={"file": ("new.txt", b"pwned", "text/plain")},
    )

    assert response.status_code == 404
    assert not (other_dir / "new.txt").exists()


# --- delete --------------------------------------------------------------


def test_delete_returns_503_when_not_configured(client: TestClient) -> None:
    response = client.delete("/api/v1/files", params={"path": "a.txt"})

    assert response.status_code == 503


def test_delete_removes_an_existing_file(client: TestClient, tmp_path: Path) -> None:
    _write(tmp_path, "gone.txt")
    _install_provider(client, tmp_path)

    response = client.delete("/api/v1/files", params={"path": "gone.txt"})

    assert response.status_code == 204
    assert not (tmp_path / "gone.txt").exists()


def test_delete_returns_404_for_an_unknown_file(client: TestClient, tmp_path: Path) -> None:
    _install_provider(client, tmp_path)

    response = client.delete("/api/v1/files", params={"path": "nonexistent.txt"})

    assert response.status_code == 404


def test_delete_returns_404_and_does_not_remove_a_directory(
    client: TestClient, tmp_path: Path
) -> None:
    (tmp_path / "dir").mkdir()
    _install_provider(client, tmp_path)

    response = client.delete("/api/v1/files", params={"path": "dir"})

    assert response.status_code == 404
    assert (tmp_path / "dir").is_dir()


@pytest.mark.parametrize("attack_path", _TRAVERSAL_ATTACKS)
def test_delete_returns_404_for_a_traversal_attempt(
    client: TestClient, tmp_path: Path, attack_path: str
) -> None:
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    _write(other_dir, "secret.txt", content=b"outside")
    sandbox_dir = tmp_path / "sandbox"
    sandbox_dir.mkdir()
    _install_provider(client, sandbox_dir)

    response = client.delete("/api/v1/files", params={"path": attack_path})

    assert response.status_code == 404
    assert (other_dir / "secret.txt").exists()


@pytest.mark.parametrize("attack_path", _ABSOLUTE_ATTACKS)
def test_delete_returns_404_for_an_absolute_path_attempt(
    client: TestClient, tmp_path: Path, attack_path: str
) -> None:
    _install_provider(client, tmp_path)

    response = client.delete("/api/v1/files", params={"path": attack_path})

    assert response.status_code == 404


# --- content --------------------------------------------------------------


def test_content_returns_503_when_not_configured(client: TestClient) -> None:
    response = client.get("/api/v1/files/content", params={"path": "a.txt"})

    assert response.status_code == 503


def test_content_serves_the_real_file(client: TestClient, tmp_path: Path) -> None:
    _write(tmp_path, "file.txt", content=b"real-file-bytes")
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files/content", params={"path": "file.txt"})

    assert response.status_code == 200
    assert response.content == b"real-file-bytes"


def test_content_returns_404_for_an_unknown_file(client: TestClient, tmp_path: Path) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files/content", params={"path": "nonexistent.txt"})

    assert response.status_code == 404


@pytest.mark.parametrize("attack_path", _TRAVERSAL_ATTACKS)
def test_content_returns_404_for_a_traversal_attempt(
    client: TestClient, tmp_path: Path, attack_path: str
) -> None:
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    _write(other_dir, "secret.txt", content=b"outside")
    sandbox_dir = tmp_path / "sandbox"
    sandbox_dir.mkdir()
    _install_provider(client, sandbox_dir)

    response = client.get("/api/v1/files/content", params={"path": attack_path})

    assert response.status_code == 404
    assert response.content != b"outside"


@pytest.mark.parametrize("attack_path", _ABSOLUTE_ATTACKS)
def test_content_returns_404_for_an_absolute_path_attempt(
    client: TestClient, tmp_path: Path, attack_path: str
) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files/content", params={"path": attack_path})

    assert response.status_code == 404


def test_content_returns_404_for_a_null_byte_path_attempt(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/files/content", params={"path": "secret.txt\x00.jpg"})

    assert response.status_code == 404


def test_openapi_schema_documents_the_files_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/files/status"]
    assert "get" in paths["/api/v1/files"]
    assert "post" in paths["/api/v1/files/upload"]
    assert "delete" in paths["/api/v1/files"]
    assert "get" in paths["/api/v1/files/content"]
