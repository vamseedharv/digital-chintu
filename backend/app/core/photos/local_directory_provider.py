"""Local-filesystem-backed photo source (027_Photo_Frame) — lists image
files from a single, non-recursive directory an operator points this at
(their own photos, already present on the machine running the backend).
See docs/features/027_Photo_Frame.md's "Provider decision" for why this
ships as the only real provider in this version: it needs no account,
no OAuth, no third-party API at all — the simplest, most universally
available source for "a slideshow of the household's own photos," and
the one explicitly asked for as the minimum bar ("local files at
minimum").

Deliberately non-recursive (top-level directory only) — the simplest
mental model ("point this at a folder of photos"), and avoids symlink
loops or accidentally slurping in a huge nested library. Revisit only
if a real need for subfolders emerges.
"""

from pathlib import Path

from app.domain.photos import Photo, PhotoProviderError

_IMAGE_EXTENSIONS = {".jpg", ".jpeg", ".png", ".gif", ".webp", ".bmp"}


class LocalDirectoryPhotoProvider:
    """Implements `app.domain.photos.PhotoProvider`."""

    def __init__(self, directory: str | Path) -> None:
        self._directory = Path(directory)

    def list_photos(self) -> list[Photo]:
        try:
            entries = [
                entry
                for entry in self._directory.iterdir()
                if entry.is_file() and entry.suffix.lower() in _IMAGE_EXTENSIONS
            ]
        except OSError as exc:
            raise PhotoProviderError(f"Could not read photo directory: {exc}") from exc
        return [Photo(id=entry.name) for entry in sorted(entries, key=lambda entry: entry.name)]

    def resolve_path(self, photo_id: str) -> Path | None:
        # Joining with an absolute `photo_id` would make pathlib discard
        # `self._directory` entirely (a well-known `Path.__truediv__`
        # behavior) — but the containment check below still catches
        # that case (an absolute path elsewhere on disk can never be
        # `relative_to` this directory), same as it catches `../`
        # traversal. Resolving both sides before comparing handles
        # symlinks/`.`/`..` consistently.
        try:
            base = self._directory.resolve()
            candidate = (self._directory / photo_id).resolve()
            candidate.relative_to(base)
        except (ValueError, OSError):
            return None
        if not candidate.is_file() or candidate.suffix.lower() not in _IMAGE_EXTENSIONS:
            return None
        return candidate
