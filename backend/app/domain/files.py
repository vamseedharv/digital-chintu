"""Domain-level concepts for the sandboxed file manager (035_File_Manager)
— framework-independent, no filesystem/Pydantic coupling beyond pathlib's
own `Path` (mirrors app/domain/photos.py's own precedent). See
docs/features/035_File_Manager.md.
"""

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class FileEntry:
    """One file or directory inside the sandbox. `path` is a POSIX-style
    path relative to the sandbox root (e.g. `"photos/beach.jpg"`, `""`
    meaning the root itself is never a valid entry but a subdirectory's
    own path never starts or ends with `/`) — the identifier every other
    operation (list/upload/delete/download) takes as input. An absolute
    filesystem path never crosses this boundary — see
    app/core/files/local_directory_provider.py's own "Security"
    docstring for where that's enforced."""

    path: str
    name: str
    is_directory: bool
    size_bytes: int | None
    modified_at: datetime


class FileManagerError(Exception):
    """Raised by a `FileManagerProvider` implementation for an
    operational failure other than "the path doesn't exist / isn't
    valid" (which resolves to `None`/`False` instead — see below,
    mirroring `PhotoProvider.resolve_path`'s own `None`-means-not-found
    shape). Caught by app/services/file_manager_service.py, never
    expected to escape it."""


class FileManagerProvider(Protocol):
    """A pluggable sandboxed file store — the interface
    app/services/file_manager_service.py depends on, so tests can inject
    a fake instead of touching the real filesystem. The only real
    implementation today is
    app/core/files/local_directory_provider.py's
    `LocalDirectoryFileProvider`. Every method takes a sandbox-relative
    path, never an absolute one, and every implementation must reject
    any path that would resolve outside the sandbox root — see that
    module's own "Security" docstring for the actual defense, which this
    Protocol's shape exists specifically to make a single, exhaustively
    testable choke point for."""

    def list_dir(self, relative_path: str) -> list[FileEntry] | None:
        """`None` means `relative_path` doesn't resolve to a real,
        in-sandbox directory (unknown, a file, or a traversal attempt) —
        the caller turns that into a 404, distinct from
        `FileManagerError` (a real operational failure)."""
        ...

    def write_file(self, relative_path: str, content: bytes) -> FileEntry | None:
        """Writes `content` as a new file at `relative_path`. `None`
        means the target doesn't resolve inside the sandbox, its parent
        directory doesn't exist, or a file already at that path already
        exists (this method never overwrites — see the service's own
        docstring for why)."""
        ...

    def delete_file(self, relative_path: str) -> bool:
        """`True` if a file existed at `relative_path` and was removed.
        `False` if it doesn't resolve inside the sandbox, doesn't exist,
        or is a directory (this method never removes a directory)."""
        ...

    def resolve_file(self, relative_path: str) -> Path | None:
        """Returns the real filesystem path for an existing, in-sandbox
        *file* at `relative_path`, or `None` otherwise (unknown, a
        traversal attempt, or a directory)."""
        ...
