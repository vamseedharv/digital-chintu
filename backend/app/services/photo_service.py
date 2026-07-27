"""Business logic for the Photo Frame slideshow (027_Photo_Frame):
delegates to a pluggable `PhotoProvider`, and turns "no source
configured" or "the provider failed" into a single `PhotoUnavailable` a
caller (the REST endpoint) can catch and react to however fits its own
context — mirrors app/services/weather_service.py's `WeatherUnavailable`
shape. A directory that's configured but genuinely empty is a valid,
non-error empty result (mirrors app/services/news_service.py's own "an
empty feed is not an error" precedent) — only a *missing* source (no
provider constructed at all, or the provider itself failing to read it)
counts as unavailable.
"""

import logging

from app.domain.photos import Photo, PhotoProvider, PhotoProviderError

logger = logging.getLogger(__name__)


class PhotoUnavailable(Exception):
    """No photo source is configured, or the configured provider failed
    to respond. Always fails soft — never raised past this module
    without being deliberately caught by a caller."""


class PhotoService:
    def __init__(self, provider: PhotoProvider | None, *, max_photos: int) -> None:
        self._provider = provider
        self._max_photos = max_photos

    @property
    def available(self) -> bool:
        """Whether a photo source is *configured* — not a live
        reachability check (mirrors app/services/search_service.py's
        own `available` property)."""
        return self._provider is not None

    def list_photos(self) -> list[Photo]:
        if self._provider is None:
            raise PhotoUnavailable(
                "Photo Frame isn't configured — set PHOTO_FRAME_DIRECTORY."
            )
        try:
            return self._provider.list_photos()[: self._max_photos]
        except PhotoProviderError as exc:
            logger.exception("Photo provider failed")
            raise PhotoUnavailable(f"Photo provider failed: {exc}") from exc

    def resolve_path(self, photo_id: str) -> str | None:
        """Returns a filesystem path (as `str`, for FastAPI's
        `FileResponse`) or `None` if the id doesn't resolve to a real
        photo — the caller (the REST endpoint) turns that into a `404`,
        distinct from the `PhotoUnavailable` a missing/failed source
        raises here."""
        if self._provider is None:
            raise PhotoUnavailable(
                "Photo Frame isn't configured — set PHOTO_FRAME_DIRECTORY."
            )
        path = self._provider.resolve_path(photo_id)
        return str(path) if path is not None else None
