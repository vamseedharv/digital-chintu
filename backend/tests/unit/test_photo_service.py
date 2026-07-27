from pathlib import Path

import pytest

from app.domain.photos import Photo, PhotoProviderError
from app.services.photo_service import PhotoService, PhotoUnavailable

_PHOTOS = [Photo(id="a.jpg"), Photo(id="b.jpg"), Photo(id="c.jpg")]


class _FakeProvider:
    def __init__(self, photos: list[Photo] | None = None, *, raises: bool = False) -> None:
        self._photos = photos if photos is not None else _PHOTOS
        self._raises = raises

    def list_photos(self) -> list[Photo]:
        if self._raises:
            raise PhotoProviderError("boom")
        return self._photos

    def resolve_path(self, photo_id: str) -> Path | None:
        if photo_id == "known.jpg":
            return Path("/fake/known.jpg")
        return None


def test_available_is_false_when_no_provider_is_configured() -> None:
    service = PhotoService(None, max_photos=10)

    assert service.available is False


def test_available_is_true_when_a_provider_is_configured() -> None:
    service = PhotoService(_FakeProvider(), max_photos=10)

    assert service.available is True


def test_list_photos_returns_the_providers_photos() -> None:
    service = PhotoService(_FakeProvider(_PHOTOS), max_photos=10)

    assert service.list_photos() == _PHOTOS


def test_list_photos_truncates_to_max_photos() -> None:
    service = PhotoService(_FakeProvider(_PHOTOS), max_photos=2)

    assert service.list_photos() == _PHOTOS[:2]


def test_list_photos_raises_when_no_provider_is_configured() -> None:
    service = PhotoService(None, max_photos=10)

    with pytest.raises(PhotoUnavailable, match="isn't configured"):
        service.list_photos()


def test_list_photos_raises_photo_unavailable_when_the_provider_fails() -> None:
    service = PhotoService(_FakeProvider(raises=True), max_photos=10)

    with pytest.raises(PhotoUnavailable, match="Photo provider failed"):
        service.list_photos()


def test_list_photos_returns_an_empty_list_when_there_are_no_photos() -> None:
    service = PhotoService(_FakeProvider([]), max_photos=10)

    assert service.list_photos() == []


def test_resolve_path_returns_the_providers_path_for_a_known_id() -> None:
    service = PhotoService(_FakeProvider(), max_photos=10)

    assert service.resolve_path("known.jpg") == str(Path("/fake/known.jpg"))


def test_resolve_path_returns_none_for_an_unknown_id() -> None:
    service = PhotoService(_FakeProvider(), max_photos=10)

    assert service.resolve_path("unknown.jpg") is None


def test_resolve_path_raises_when_no_provider_is_configured() -> None:
    service = PhotoService(None, max_photos=10)

    with pytest.raises(PhotoUnavailable, match="isn't configured"):
        service.resolve_path("anything.jpg")
