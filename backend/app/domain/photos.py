"""Domain-level concepts for the Photo Frame slideshow (027_Photo_Frame)
— framework-independent, no filesystem/Pydantic coupling. See
docs/features/027_Photo_Frame.md.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class Photo:
    """One image available to the slideshow. `id` is an opaque,
    URL-safe identifier a caller can round-trip back into
    `PhotoProvider.resolve_path()` — it happens to be the filename for
    `LocalDirectoryPhotoProvider`, but callers should treat it as
    opaque, not assume that shape (a future remote provider's ids
    won't be filenames)."""

    id: str


class PhotoProviderError(Exception):
    """Raised by a `PhotoProvider` implementation when listing photos
    fails for a reason other than "there simply aren't any" (e.g. the
    configured source is unreachable). Caught by
    app/services/photo_service.py, never expected to escape it."""


class PhotoProvider(Protocol):
    """A pluggable photo source — the interface
    app/services/photo_service.py depends on, so tests can inject a
    fake instead of touching the real filesystem. The only real
    implementation today is
    app/core/photos/local_directory_provider.py's
    `LocalDirectoryPhotoProvider`. Deliberately generic enough that a
    future remote source (e.g. a self-hosted photo server) could
    implement the same two methods without this protocol changing —
    see docs/features/027_Photo_Frame.md's "Provider decision" for why
    no remote provider ships in this version."""

    def list_photos(self) -> list[Photo]: ...

    def resolve_path(self, photo_id: str) -> Path | None: ...
