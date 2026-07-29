from datetime import UTC, datetime
from pathlib import Path

import pytest

from app.domain.files import FileEntry, FileManagerError
from app.services.file_manager_service import (
    DirectoryNotFound,
    FileAlreadyExists,
    FileManagerService,
    FileManagerUnavailable,
    FileTooLarge,
    InvalidFilename,
)

_NOW = datetime(2026, 1, 1, tzinfo=UTC)
_ENTRIES = [
    FileEntry(path="a.txt", name="a.txt", is_directory=False, size_bytes=1, modified_at=_NOW),
    FileEntry(path="b.txt", name="b.txt", is_directory=False, size_bytes=2, modified_at=_NOW),
]


class _FakeProvider:
    def __init__(
        self,
        *,
        entries: list[FileEntry] | None = None,
        list_dir_raises: bool = False,
        write_raises: bool = False,
        write_returns_none: bool = False,
        delete_raises: bool = False,
        known_directories: tuple[str, ...] = ("",),
    ) -> None:
        self._entries = entries if entries is not None else _ENTRIES
        self._list_dir_raises = list_dir_raises
        self._write_raises = write_raises
        self._write_returns_none = write_returns_none
        self._delete_raises = delete_raises
        self._known_directories = known_directories
        self.written: tuple[str, bytes] | None = None
        self.deleted: str | None = None

    def list_dir(self, relative_path: str) -> list[FileEntry] | None:
        if self._list_dir_raises:
            raise FileManagerError("boom")
        if relative_path not in self._known_directories:
            return None
        return self._entries

    def write_file(self, relative_path: str, content: bytes) -> FileEntry | None:
        if self._write_raises:
            raise FileManagerError("boom")
        if self._write_returns_none:
            return None
        self.written = (relative_path, content)
        return FileEntry(
            path=relative_path,
            name=relative_path.rsplit("/", 1)[-1],
            is_directory=False,
            size_bytes=len(content),
            modified_at=_NOW,
        )

    def delete_file(self, relative_path: str) -> bool:
        if self._delete_raises:
            raise FileManagerError("boom")
        self.deleted = relative_path
        return relative_path == "known.txt"

    def resolve_file(self, relative_path: str) -> Path | None:
        if relative_path == "known.txt":
            return Path("/fake/known.txt")
        return None


def _service(
    provider: _FakeProvider | None,
    *,
    max_upload_bytes: int = 1024,
    max_list_entries: int = 100,
) -> FileManagerService:
    return FileManagerService(
        provider,
        max_upload_bytes=max_upload_bytes,
        max_list_entries=max_list_entries,
    )


# --- available / max_upload_bytes --------------------------------------------------------------


def test_available_is_false_when_no_provider_is_configured() -> None:
    assert _service(None).available is False


def test_available_is_true_when_a_provider_is_configured() -> None:
    assert _service(_FakeProvider()).available is True


def test_max_upload_bytes_is_exposed_even_when_unavailable() -> None:
    assert _service(None, max_upload_bytes=42).max_upload_bytes == 42


# --- list_dir --------------------------------------------------------------


def test_list_dir_returns_the_providers_entries() -> None:
    assert _service(_FakeProvider()).list_dir("") == _ENTRIES


def test_list_dir_truncates_to_max_list_entries() -> None:
    assert _service(_FakeProvider(), max_list_entries=1).list_dir("") == _ENTRIES[:1]


def test_list_dir_returns_none_for_an_unknown_directory() -> None:
    assert _service(_FakeProvider()).list_dir("nope") is None


def test_list_dir_raises_when_no_provider_is_configured() -> None:
    with pytest.raises(FileManagerUnavailable, match="isn't configured"):
        _service(None).list_dir("")


def test_list_dir_raises_file_manager_unavailable_when_the_provider_fails() -> None:
    with pytest.raises(FileManagerUnavailable, match="Could not list directory"):
        _service(_FakeProvider(list_dir_raises=True)).list_dir("")


# --- upload_file --------------------------------------------------------------


def test_upload_file_writes_via_the_provider_and_returns_its_entry() -> None:
    provider = _FakeProvider()
    entry = _service(provider).upload_file("", "new.txt", b"hello")

    assert entry.path == "new.txt"
    assert provider.written == ("new.txt", b"hello")


def test_upload_file_targets_the_given_directory() -> None:
    provider = _FakeProvider(known_directories=("sub",))
    _service(provider).upload_file("sub", "new.txt", b"hello")

    assert provider.written is not None
    assert provider.written[0] == "sub/new.txt"


def test_upload_file_strips_and_validates_the_filename() -> None:
    provider = _FakeProvider()
    entry = _service(provider).upload_file("", "  spaced.txt  ", b"hello")

    assert entry.name == "spaced.txt"


@pytest.mark.parametrize(
    "bad_filename",
    ["", "   ", "a/b.txt", "a\\b.txt", ".", "..", "x" * 256, "bad\x00.txt"],
)
def test_upload_file_rejects_an_invalid_filename(bad_filename: str) -> None:
    with pytest.raises(InvalidFilename):
        _service(_FakeProvider()).upload_file("", bad_filename, b"hello")


def test_upload_file_rejects_content_over_the_configured_limit() -> None:
    with pytest.raises(FileTooLarge):
        _service(_FakeProvider(), max_upload_bytes=4).upload_file("", "big.txt", b"12345")


def test_upload_file_raises_when_the_target_directory_does_not_exist() -> None:
    with pytest.raises(DirectoryNotFound):
        _service(_FakeProvider(known_directories=())).upload_file("missing", "new.txt", b"x")


def test_upload_file_raises_file_already_exists_when_the_provider_declines_to_overwrite() -> None:
    with pytest.raises(FileAlreadyExists):
        _service(_FakeProvider(write_returns_none=True)).upload_file("", "dup.txt", b"x")


def test_upload_file_raises_when_no_provider_is_configured() -> None:
    with pytest.raises(FileManagerUnavailable, match="isn't configured"):
        _service(None).upload_file("", "new.txt", b"x")


def test_upload_file_raises_file_manager_unavailable_when_the_provider_fails() -> None:
    with pytest.raises(FileManagerUnavailable, match="Could not save file"):
        _service(_FakeProvider(write_raises=True)).upload_file("", "new.txt", b"x")


# --- delete_file --------------------------------------------------------------


def test_delete_file_returns_the_providers_result() -> None:
    assert _service(_FakeProvider()).delete_file("known.txt") is True
    assert _service(_FakeProvider()).delete_file("unknown.txt") is False


def test_delete_file_raises_when_no_provider_is_configured() -> None:
    with pytest.raises(FileManagerUnavailable, match="isn't configured"):
        _service(None).delete_file("known.txt")


def test_delete_file_raises_file_manager_unavailable_when_the_provider_fails() -> None:
    with pytest.raises(FileManagerUnavailable, match="Could not delete file"):
        _service(_FakeProvider(delete_raises=True)).delete_file("known.txt")


# --- resolve_file --------------------------------------------------------------


def test_resolve_file_returns_the_providers_path_as_a_string() -> None:
    assert _service(_FakeProvider()).resolve_file("known.txt") == str(Path("/fake/known.txt"))


def test_resolve_file_returns_none_for_an_unknown_path() -> None:
    assert _service(_FakeProvider()).resolve_file("unknown.txt") is None


def test_resolve_file_raises_when_no_provider_is_configured() -> None:
    with pytest.raises(FileManagerUnavailable, match="isn't configured"):
        _service(None).resolve_file("known.txt")
