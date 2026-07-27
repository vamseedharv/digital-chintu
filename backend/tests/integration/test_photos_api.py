"""Integration tests for the Photo Frame slideshow (027_Photo_Frame). See
docs/features/027_Photo_Frame.md. `client` (tests/conftest.py) constructs
the app with no `PHOTO_FRAME_DIRECTORY` configured, so
`GET /api/v1/photos/status` starts out unavailable. Tests that need real
photos install a real `LocalDirectoryPhotoProvider` pointed at a `tmp_path`
directory — no fake provider is needed here (unlike the network-calling
Phase 5 features), since reading a real temp directory is fast and safe
to exercise directly in a test.
"""

from pathlib import Path

from fastapi.testclient import TestClient

from app.core.photos.local_directory_provider import LocalDirectoryPhotoProvider
from app.services.photo_service import PhotoService


def _install_provider(client: TestClient, directory: Path, *, max_photos: int = 200) -> None:
    client.app.state.photo_service = PhotoService(  # type: ignore[attr-defined]
        LocalDirectoryPhotoProvider(directory), max_photos=max_photos
    )


def _write(directory: Path, name: str, content: bytes = b"fake-image-bytes") -> Path:
    file_path = directory / name
    file_path.write_bytes(content)
    return file_path


def test_status_reports_unavailable_when_nothing_is_configured(client: TestClient) -> None:
    response = client.get("/api/v1/photos/status")

    assert response.status_code == 200
    body = response.json()
    assert body["available"] is False
    assert isinstance(body["slide_seconds"], float)


def test_status_reports_available_once_a_directory_is_configured(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/photos/status")

    assert response.json()["available"] is True


def test_list_photos_returns_503_when_not_configured(client: TestClient) -> None:
    response = client.get("/api/v1/photos")

    assert response.status_code == 503


def test_list_photos_returns_photos_from_a_real_directory(
    client: TestClient, tmp_path: Path
) -> None:
    _write(tmp_path, "b.jpg")
    _write(tmp_path, "a.png")
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/photos")

    assert response.status_code == 200
    assert response.json() == {"photos": [{"id": "a.png"}, {"id": "b.jpg"}]}


def test_list_photos_returns_an_empty_list_for_an_empty_directory(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/photos")

    assert response.json() == {"photos": []}


def test_list_photos_truncates_to_max_photos(client: TestClient, tmp_path: Path) -> None:
    for name in ("a.jpg", "b.jpg", "c.jpg"):
        _write(tmp_path, name)
    _install_provider(client, tmp_path, max_photos=2)

    response = client.get("/api/v1/photos")

    assert len(response.json()["photos"]) == 2


def test_get_photo_image_returns_503_when_not_configured(client: TestClient) -> None:
    response = client.get("/api/v1/photos/anything.jpg/image")

    assert response.status_code == 503


def test_get_photo_image_serves_the_real_file(client: TestClient, tmp_path: Path) -> None:
    _write(tmp_path, "photo.jpg", content=b"real-photo-bytes")
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/photos/photo.jpg/image")

    assert response.status_code == 200
    assert response.content == b"real-photo-bytes"


def test_get_photo_image_returns_404_for_an_unknown_id(
    client: TestClient, tmp_path: Path
) -> None:
    _install_provider(client, tmp_path)

    response = client.get("/api/v1/photos/nonexistent.jpg/image")

    assert response.status_code == 404


def test_get_photo_image_returns_404_for_a_traversal_attempt(
    client: TestClient, tmp_path: Path
) -> None:
    other_dir = tmp_path / "other"
    other_dir.mkdir()
    _write(other_dir, "secret.jpg", content=b"outside")
    photos_dir = tmp_path / "photos"
    photos_dir.mkdir()
    _install_provider(client, photos_dir)

    response = client.get("/api/v1/photos/..%2Fother%2Fsecret.jpg/image")

    assert response.status_code == 404


def test_openapi_schema_documents_the_photos_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "get" in paths["/api/v1/photos/status"]
    assert "get" in paths["/api/v1/photos"]
    assert "get" in paths["/api/v1/photos/{photo_id}/image"]
