"""Business logic for the sandboxed file manager (035_File_Manager):
validates filenames/upload size before delegating to a pluggable
`FileManagerProvider`, and turns "no sandbox configured" or "the
provider failed" into a single `FileManagerUnavailable` a caller (the
REST endpoint) can catch — mirrors app/services/photo_service.py's
`PhotoUnavailable` shape. Every other outcome (bad filename, oversized
upload, missing target directory, a file already there) gets its own
small exception type so the endpoint can map each to the right HTTP
status without re-deriving "what actually went wrong" from a shared one.
"""

import logging

from app.domain.files import FileEntry, FileManagerError, FileManagerProvider

logger = logging.getLogger(__name__)

_MAX_FILENAME_LENGTH = 255


class FileManagerUnavailable(Exception):
    """No sandbox directory is configured, or the configured provider
    failed. Always fails soft — never raised past this module without
    being deliberately caught by a caller."""


class InvalidFilename(Exception):
    """The supplied filename fails basic structural validation (blank,
    contains a path separator, is `.`/`..`, a null byte, or too long) —
    rejected before ever reaching the provider, since a filename is
    never supposed to itself introduce directory structure (that's what
    the separate `directory` field is for) — see
    docs/features/035_File_Manager.md's "Security" section."""


class FileTooLarge(Exception):
    """The uploaded content exceeded the configured
    `FILE_MANAGER_MAX_UPLOAD_BYTES` limit."""


class DirectoryNotFound(Exception):
    """The upload's target directory doesn't resolve to a real, in-
    sandbox directory."""


class FileAlreadyExists(Exception):
    """A file already exists at the upload's target path —
    `write_file()` never overwrites; the caller must delete the
    existing file first if replacement is actually intended."""


class FileManagerService:
    def __init__(
        self,
        provider: FileManagerProvider | None,
        *,
        max_upload_bytes: int,
        max_list_entries: int,
    ) -> None:
        self._provider = provider
        self._max_upload_bytes = max_upload_bytes
        self._max_list_entries = max_list_entries

    @property
    def available(self) -> bool:
        """Whether a sandbox root is *configured* — not a live
        reachability check (mirrors app/services/search_service.py's
        own `available` property)."""
        return self._provider is not None

    @property
    def max_upload_bytes(self) -> int:
        return self._max_upload_bytes

    def list_dir(self, relative_path: str) -> list[FileEntry] | None:
        """`None` means `relative_path` doesn't resolve to a real,
        in-sandbox directory — the caller turns that into a `404`,
        distinct from the `FileManagerUnavailable` a missing/failed
        sandbox raises here."""
        provider = self._require_provider()
        try:
            entries = provider.list_dir(relative_path)
        except FileManagerError as exc:
            logger.exception("File manager provider failed to list a directory")
            raise FileManagerUnavailable(f"Could not list directory: {exc}") from exc
        if entries is None:
            return None
        return entries[: self._max_list_entries]

    def upload_file(self, directory: str, filename: str, content: bytes) -> FileEntry:
        provider = self._require_provider()
        validated_name = self._validate_filename(filename)
        if len(content) > self._max_upload_bytes:
            raise FileTooLarge(f"Upload exceeds the {self._max_upload_bytes}-byte limit")
        target = f"{directory}/{validated_name}" if directory else validated_name
        try:
            if provider.list_dir(directory) is None:
                raise DirectoryNotFound(directory)
            entry = provider.write_file(target, content)
        except FileManagerError as exc:
            logger.exception("File manager provider failed to write a file")
            raise FileManagerUnavailable(f"Could not save file: {exc}") from exc
        if entry is None:
            raise FileAlreadyExists(target)
        return entry

    def delete_file(self, relative_path: str) -> bool:
        provider = self._require_provider()
        try:
            return provider.delete_file(relative_path)
        except FileManagerError as exc:
            logger.exception("File manager provider failed to delete a file")
            raise FileManagerUnavailable(f"Could not delete file: {exc}") from exc

    def resolve_file(self, relative_path: str) -> str | None:
        """Returns a filesystem path (as `str`, for FastAPI's
        `FileResponse`) or `None` if the path doesn't resolve to a real,
        in-sandbox file."""
        provider = self._require_provider()
        path = provider.resolve_file(relative_path)
        return str(path) if path is not None else None

    def _require_provider(self) -> FileManagerProvider:
        if self._provider is None:
            raise FileManagerUnavailable("File Manager isn't configured — set FILE_MANAGER_ROOT.")
        return self._provider

    @staticmethod
    def _validate_filename(filename: str) -> str:
        stripped = filename.strip()
        if not stripped:
            raise InvalidFilename("filename must not be blank")
        if "\x00" in stripped:
            raise InvalidFilename("filename must not contain a null byte")
        if "/" in stripped or "\\" in stripped:
            raise InvalidFilename("filename must not contain a path separator")
        if stripped in (".", ".."):
            raise InvalidFilename("filename must not be '.' or '..'")
        if len(stripped) > _MAX_FILENAME_LENGTH:
            raise InvalidFilename(f"filename must be {_MAX_FILENAME_LENGTH} characters or fewer")
        return stripped
