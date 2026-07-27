from pathlib import Path

import pytest

from app.core.photos.local_directory_provider import LocalDirectoryPhotoProvider
from app.domain.photos import PhotoProviderError


def _write(path: Path, name: str, content: bytes = b"fake-image-bytes") -> Path:
    file_path = path / name
    file_path.write_bytes(content)
    return file_path


def test_list_photos_returns_image_files_sorted_by_name(tmp_path: Path) -> None:
    _write(tmp_path, "b.jpg")
    _write(tmp_path, "a.png")
    _write(tmp_path, "c.webp")

    provider = LocalDirectoryPhotoProvider(tmp_path)

    photos = provider.list_photos()

    assert [photo.id for photo in photos] == ["a.png", "b.jpg", "c.webp"]


def test_list_photos_is_case_insensitive_on_extension(tmp_path: Path) -> None:
    _write(tmp_path, "photo.JPG")
    _write(tmp_path, "photo2.PnG")

    provider = LocalDirectoryPhotoProvider(tmp_path)

    photos = provider.list_photos()

    assert {photo.id for photo in photos} == {"photo.JPG", "photo2.PnG"}


def test_list_photos_skips_non_image_files(tmp_path: Path) -> None:
    _write(tmp_path, "photo.jpg")
    _write(tmp_path, "notes.txt")
    _write(tmp_path, "archive.zip")

    provider = LocalDirectoryPhotoProvider(tmp_path)

    photos = provider.list_photos()

    assert [photo.id for photo in photos] == ["photo.jpg"]


def test_list_photos_skips_subdirectories(tmp_path: Path) -> None:
    _write(tmp_path, "photo.jpg")
    (tmp_path / "subdir").mkdir()
    _write(tmp_path / "subdir", "nested.jpg")

    provider = LocalDirectoryPhotoProvider(tmp_path)

    photos = provider.list_photos()

    assert [photo.id for photo in photos] == ["photo.jpg"]


def test_list_photos_raises_provider_error_when_directory_does_not_exist(tmp_path: Path) -> None:
    provider = LocalDirectoryPhotoProvider(tmp_path / "does-not-exist")

    with pytest.raises(PhotoProviderError):
        provider.list_photos()


def test_list_photos_returns_empty_list_for_an_empty_directory(tmp_path: Path) -> None:
    provider = LocalDirectoryPhotoProvider(tmp_path)

    assert provider.list_photos() == []


def test_resolve_path_returns_the_correct_path_for_a_known_photo(tmp_path: Path) -> None:
    _write(tmp_path, "photo.jpg")
    provider = LocalDirectoryPhotoProvider(tmp_path)

    resolved = provider.resolve_path("photo.jpg")

    assert resolved == (tmp_path / "photo.jpg").resolve()


def test_resolve_path_returns_none_for_an_unknown_id(tmp_path: Path) -> None:
    provider = LocalDirectoryPhotoProvider(tmp_path)

    assert provider.resolve_path("nonexistent.jpg") is None


def test_resolve_path_returns_none_for_a_relative_traversal_attempt(tmp_path: Path) -> None:
    secret_dir = tmp_path.parent
    _write(secret_dir, "secret.jpg", content=b"outside")
    photos_dir = tmp_path / "photos"
    photos_dir.mkdir()
    provider = LocalDirectoryPhotoProvider(photos_dir)

    assert provider.resolve_path("../secret.jpg") is None


def test_resolve_path_returns_none_for_an_absolute_path_id(tmp_path: Path) -> None:
    outside_file = _write(tmp_path, "outside.jpg", content=b"outside")
    photos_dir = tmp_path / "photos"
    photos_dir.mkdir()
    provider = LocalDirectoryPhotoProvider(photos_dir)

    assert provider.resolve_path(str(outside_file)) is None


def test_resolve_path_returns_none_for_a_non_image_file(tmp_path: Path) -> None:
    _write(tmp_path, "notes.txt")
    provider = LocalDirectoryPhotoProvider(tmp_path)

    assert provider.resolve_path("notes.txt") is None


def test_resolve_path_returns_none_for_a_directory(tmp_path: Path) -> None:
    (tmp_path / "subdir.jpg").mkdir()
    provider = LocalDirectoryPhotoProvider(tmp_path)

    assert provider.resolve_path("subdir.jpg") is None
