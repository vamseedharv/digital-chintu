"""Unit tests for LocalDirectoryFileProvider (035_File_Manager), with a
dedicated focus on `_safe_join`'s path-traversal defenses — this feature
is explicitly security-sensitive (docs/features/035_File_Manager.md),
so every traversal vector the module's own docstring claims to defend
against gets its own test here, exercised through the public methods
(list_dir/write_file/delete_file/resolve_file) rather than by reaching
into the private `_safe_join` directly.
"""

from pathlib import Path

import pytest

from app.core.files.local_directory_provider import LocalDirectoryFileProvider
from app.domain.files import FileManagerError

# --- Attack-case fixtures -------------------------------------------------

_TRAVERSAL_PATHS = [
    "../secret.txt",
    "../../secret.txt",
    "subdir/../../secret.txt",
    "..",
    "..\\secret.txt",
    "..\\..\\secret.txt",
    "subdir\\..\\..\\secret.txt",
]

_ABSOLUTE_PATHS = [
    "/etc/passwd",
    "/secret.txt",
    "C:\\Windows\\System32",
    "C:/Windows/System32",
    "\\\\server\\share\\secret.txt",
]

_NULL_BYTE_PATHS = [
    "secret.txt\x00.jpg",
    "\x00secret.txt",
    "sub\x00dir/secret.txt",
]


def _write(path: Path, name: str, content: bytes = b"hello") -> Path:
    file_path = path / name
    file_path.write_bytes(content)
    return file_path


def _sandbox(tmp_path: Path) -> tuple[LocalDirectoryFileProvider, Path]:
    """A sandbox dir with a sibling "secret" file outside it — the
    traversal target every attack-case test below tries to reach."""
    secret_dir = tmp_path / "outside"
    secret_dir.mkdir()
    _write(secret_dir, "secret.txt", content=b"top-secret")
    sandbox_dir = tmp_path / "sandbox"
    sandbox_dir.mkdir()
    return LocalDirectoryFileProvider(sandbox_dir), sandbox_dir


# --- list_dir --------------------------------------------------------------


def test_list_dir_returns_entries_sorted_directories_first_then_by_name(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    _write(tmp_path, "b.txt")
    _write(tmp_path, "a.txt")
    (tmp_path / "zdir").mkdir()

    entries = provider.list_dir("")

    assert entries is not None
    assert [(e.name, e.is_directory) for e in entries] == [
        ("zdir", True),
        ("a.txt", False),
        ("b.txt", False),
    ]


def test_list_dir_supports_nested_subdirectories(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    (tmp_path / "sub").mkdir()
    _write(tmp_path / "sub", "nested.txt")

    entries = provider.list_dir("sub")

    assert entries is not None
    assert [e.path for e in entries] == ["sub/nested.txt"]


def test_list_dir_reports_a_file_size_and_a_directory_none_size(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    _write(tmp_path, "file.txt", content=b"12345")
    (tmp_path / "dir").mkdir()

    entries = provider.list_dir("")

    assert entries is not None
    by_name = {e.name: e for e in entries}
    assert by_name["file.txt"].size_bytes == 5
    assert by_name["dir"].size_bytes is None


def test_list_dir_returns_none_for_a_nonexistent_directory(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    assert provider.list_dir("does-not-exist") is None


def test_list_dir_returns_none_when_target_is_a_file_not_a_directory(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    _write(tmp_path, "file.txt")

    assert provider.list_dir("file.txt") is None


def test_list_dir_returns_empty_list_for_an_empty_directory(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    assert provider.list_dir("") == []


@pytest.mark.parametrize("attack_path", _TRAVERSAL_PATHS)
def test_list_dir_rejects_relative_traversal_attempts(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.list_dir(attack_path) is None


@pytest.mark.parametrize("attack_path", _ABSOLUTE_PATHS)
def test_list_dir_rejects_absolute_paths(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.list_dir(attack_path) is None


@pytest.mark.parametrize("attack_path", _NULL_BYTE_PATHS)
def test_list_dir_rejects_null_byte_paths(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.list_dir(attack_path) is None


def test_list_dir_skips_a_symlink_that_escapes_the_sandbox(tmp_path: Path) -> None:
    provider, sandbox_dir = _sandbox(tmp_path)
    target = tmp_path / "outside" / "secret.txt"
    link = sandbox_dir / "escape.txt"
    try:
        link.symlink_to(target)
    except OSError:
        pytest.skip("symlink creation not permitted in this environment")

    entries = provider.list_dir("")

    assert entries is not None
    assert entries == []


# --- write_file --------------------------------------------------------------


def test_write_file_creates_a_new_file_and_returns_its_entry(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    entry = provider.write_file("new.txt", b"hello world")

    assert entry is not None
    assert entry.path == "new.txt"
    assert entry.size_bytes == len(b"hello world")
    assert (tmp_path / "new.txt").read_bytes() == b"hello world"


def test_write_file_supports_a_nested_target_directory(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    (tmp_path / "sub").mkdir()

    entry = provider.write_file("sub/new.txt", b"nested")

    assert entry is not None
    assert entry.path == "sub/new.txt"


def test_write_file_never_overwrites_an_existing_file(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    _write(tmp_path, "existing.txt", content=b"original")

    result = provider.write_file("existing.txt", b"replacement")

    assert result is None
    assert (tmp_path / "existing.txt").read_bytes() == b"original"


def test_write_file_returns_none_when_the_parent_directory_does_not_exist(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    assert provider.write_file("does-not-exist/new.txt", b"content") is None


@pytest.mark.parametrize("attack_path", _TRAVERSAL_PATHS)
def test_write_file_rejects_relative_traversal_attempts(tmp_path: Path, attack_path: str) -> None:
    provider, sandbox_dir = _sandbox(tmp_path)

    assert provider.write_file(attack_path, b"pwned") is None
    assert (tmp_path / "outside" / "secret.txt").read_bytes() == b"top-secret"


@pytest.mark.parametrize("attack_path", _ABSOLUTE_PATHS)
def test_write_file_rejects_absolute_paths(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.write_file(attack_path, b"pwned") is None


@pytest.mark.parametrize("attack_path", _NULL_BYTE_PATHS)
def test_write_file_rejects_null_byte_paths(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.write_file(attack_path, b"pwned") is None


# --- delete_file --------------------------------------------------------------


def test_delete_file_removes_an_existing_file_and_returns_true(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    _write(tmp_path, "gone.txt")

    assert provider.delete_file("gone.txt") is True
    assert not (tmp_path / "gone.txt").exists()


def test_delete_file_returns_false_for_a_nonexistent_file(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    assert provider.delete_file("nonexistent.txt") is False


def test_delete_file_returns_false_and_does_not_remove_a_directory(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    (tmp_path / "dir").mkdir()

    assert provider.delete_file("dir") is False
    assert (tmp_path / "dir").is_dir()


@pytest.mark.parametrize("attack_path", _TRAVERSAL_PATHS)
def test_delete_file_rejects_relative_traversal_attempts(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.delete_file(attack_path) is False
    assert (tmp_path / "outside" / "secret.txt").exists()


@pytest.mark.parametrize("attack_path", _ABSOLUTE_PATHS)
def test_delete_file_rejects_absolute_paths(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.delete_file(attack_path) is False


# --- resolve_file --------------------------------------------------------------


def test_resolve_file_returns_the_real_path_for_an_existing_file(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    _write(tmp_path, "file.txt")

    resolved = provider.resolve_file("file.txt")

    assert resolved == (tmp_path / "file.txt").resolve()


def test_resolve_file_returns_none_for_a_nonexistent_file(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    assert provider.resolve_file("nonexistent.txt") is None


def test_resolve_file_returns_none_for_a_directory(tmp_path: Path) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    (tmp_path / "dir").mkdir()

    assert provider.resolve_file("dir") is None


@pytest.mark.parametrize("attack_path", _TRAVERSAL_PATHS)
def test_resolve_file_rejects_relative_traversal_attempts(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.resolve_file(attack_path) is None


@pytest.mark.parametrize("attack_path", _ABSOLUTE_PATHS)
def test_resolve_file_rejects_absolute_paths(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.resolve_file(attack_path) is None


@pytest.mark.parametrize("attack_path", _NULL_BYTE_PATHS)
def test_resolve_file_rejects_null_byte_paths(tmp_path: Path, attack_path: str) -> None:
    provider, _ = _sandbox(tmp_path)

    assert provider.resolve_file(attack_path) is None


# --- operational failures --------------------------------------------------------------


def test_list_dir_raises_file_manager_error_when_iterdir_fails(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    def _boom(self: Path) -> None:
        raise OSError("permission denied")

    monkeypatch.setattr(Path, "iterdir", _boom)

    with pytest.raises(FileManagerError):
        provider.list_dir("")


def test_write_file_raises_file_manager_error_on_an_unexpected_os_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)

    def _boom(self: Path, mode: str) -> None:
        raise OSError("disk full")

    monkeypatch.setattr(Path, "open", _boom)

    with pytest.raises(FileManagerError):
        provider.write_file("new.txt", b"content")


def test_delete_file_raises_file_manager_error_on_an_unexpected_os_error(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    provider = LocalDirectoryFileProvider(tmp_path)
    _write(tmp_path, "locked.txt")

    def _boom(self: Path) -> None:
        raise OSError("permission denied")

    monkeypatch.setattr(Path, "unlink", _boom)

    with pytest.raises(FileManagerError):
        provider.delete_file("locked.txt")
