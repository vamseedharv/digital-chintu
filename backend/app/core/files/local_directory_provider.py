"""Local-filesystem-backed sandboxed file store (035_File_Manager).

## Security

Every public method takes a caller-supplied, sandbox-relative path
string and must guarantee the resulting filesystem operation can never
touch anything outside `self._root`. `_safe_join` is the single choke
point every method funnels through — see its own docstring for the
exact defenses. Nothing in this module ever trusts pathlib's plain `/`
join operator on caller input without immediately re-validating
containment afterward: `Path.__truediv__` silently *discards* the left
operand when the right one is absolute (a well-documented pathlib
surprise, the same one app/core/photos/local_directory_provider.py's own
`resolve_path` already had to account for) — which would otherwise turn
"sandboxed join" into "arbitrary absolute path" for free.

Unlike `027_Photo_Frame`'s deliberately non-recursive provider, this one
supports real subdirectory browsing (a general file manager needs it) —
but every subdirectory access still goes through the exact same
`_safe_join` regardless of nesting depth, so depth itself adds no new
attack surface.
"""

import logging
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath, PureWindowsPath

from app.domain.files import FileEntry, FileManagerError

logger = logging.getLogger(__name__)


class LocalDirectoryFileProvider:
    """Implements `app.domain.files.FileManagerProvider`."""

    def __init__(self, root: str | Path) -> None:
        self._root = Path(root)

    def _safe_join(self, relative_path: str) -> Path | None:
        """The sandbox's one containment boundary. Rejects:

        - a null byte anywhere in the input (a classic filesystem-API
          confusion trick — some C-backed APIs truncate at the null,
          letting a crafted suffix smuggle a different meaning past a
          check that inspected the full string);
        - an absolute path, checked *before* ever joining — both POSIX
          (`/etc/passwd`) and Windows (`C:\\Users`, `\\\\server\\share`)
          conventions are rejected regardless of which OS this process
          is actually running on, since an attacker's input isn't
          constrained to the host's own path flavor;
        - a `..` component that would resolve outside `self._root`
          (including through a symlink inside the sandbox that points
          outside it) — caught by resolving both the root and the
          candidate (which follows symlinks) and requiring the
          resolved candidate be `relative_to` the resolved root.

        Backslashes are normalized to forward slashes first so a
        Windows-style traversal attempt (`..\\..\\secret`) is caught
        identically on every host OS, not just when this process
        happens to be running on Windows.
        """
        if "\x00" in relative_path:
            return None
        normalized = relative_path.replace("\\", "/")
        if PurePosixPath(normalized).is_absolute() or PureWindowsPath(normalized).is_absolute():
            return None
        try:
            base = self._root.resolve()
            candidate = (self._root / normalized).resolve()
            candidate.relative_to(base)
        except (ValueError, OSError):
            return None
        return candidate

    def list_dir(self, relative_path: str) -> list[FileEntry] | None:
        candidate = self._safe_join(relative_path)
        if candidate is None or not candidate.is_dir():
            return None
        try:
            entries = list(candidate.iterdir())
        except OSError as exc:
            logger.exception("Could not list directory %s", relative_path)
            raise FileManagerError(f"Could not list directory: {exc}") from exc

        base = self._root.resolve()
        result: list[FileEntry] = []
        for entry in entries:
            item = self._to_entry(entry, base)
            if item is not None:
                result.append(item)
        return sorted(result, key=lambda item: (not item.is_directory, item.name.lower()))

    def write_file(self, relative_path: str, content: bytes) -> FileEntry | None:
        candidate = self._safe_join(relative_path)
        if candidate is None or not candidate.parent.is_dir():
            return None
        try:
            # Exclusive-create ("x") — atomically fails if the target
            # already exists, rather than a separate exists()-then-write
            # check with a race between the two (see the service's own
            # docstring for why this method never overwrites at all).
            with candidate.open("xb") as handle:
                handle.write(content)
        except FileExistsError:
            return None
        except OSError as exc:
            logger.exception("Could not write file %s", relative_path)
            raise FileManagerError(f"Could not write file: {exc}") from exc
        return self._to_entry(candidate, self._root.resolve())

    def delete_file(self, relative_path: str) -> bool:
        candidate = self._safe_join(relative_path)
        if candidate is None or not candidate.is_file():
            return False
        try:
            candidate.unlink()
        except OSError as exc:
            logger.exception("Could not delete file %s", relative_path)
            raise FileManagerError(f"Could not delete file: {exc}") from exc
        return True

    def resolve_file(self, relative_path: str) -> Path | None:
        candidate = self._safe_join(relative_path)
        if candidate is None or not candidate.is_file():
            return None
        return candidate

    def _to_entry(self, entry: Path, base: Path) -> FileEntry | None:
        try:
            resolved = entry.resolve()
            rel = resolved.relative_to(base).as_posix()
            stat = entry.stat()
        except (OSError, ValueError):
            # A symlink inside the sandbox pointing outside it resolves
            # outside `base` (ValueError from relative_to) — omit it
            # from listings entirely rather than surfacing where it
            # points. A stat/resolve failure (dangling symlink, removed
            # mid-listing) is treated the same way: silently skipped,
            # not a hard error for the whole listing.
            return None
        is_dir = entry.is_dir()
        return FileEntry(
            path=rel,
            name=entry.name,
            is_directory=is_dir,
            size_bytes=None if is_dir else stat.st_size,
            modified_at=datetime.fromtimestamp(stat.st_mtime, tz=UTC),
        )
