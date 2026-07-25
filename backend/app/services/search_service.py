"""Business logic for web search (034_Search): validates the query,
delegates to a pluggable `SearchProvider`, and turns "not configured" or
"the provider failed" into a single `SearchUnavailable` a caller (the
REST endpoint, the `search` built-in intent) can catch and react to
however fits its own context — mirrors
`app/core/voice/tts_engine.py`'s `TtsUnavailable`, raised for multiple
underlying reasons but always meaning the same thing to a caller: "can't
do this right now."
"""

import logging

from app.core.validation import validate_short_text
from app.domain.search import SearchProvider, SearchProviderError, SearchResult

logger = logging.getLogger(__name__)

_MAX_QUERY_LENGTH = 200


class SearchUnavailable(Exception):
    """No provider is configured, or the configured provider failed to
    respond. Always fails soft — never raised past this module without
    being deliberately caught by a caller."""


class SearchService:
    def __init__(self, provider: SearchProvider | None, *, max_results: int) -> None:
        self._provider = provider
        self._max_results = max_results

    @property
    def available(self) -> bool:
        """Whether a provider is *configured* — not a live reachability
        check (no network call here), the same "status without probing
        the real thing" precedent `app/core/voice/runtime.py`'s
        `WakeWordRuntime` already set for its own `.status`."""
        return self._provider is not None

    def search(self, query: str) -> list[SearchResult]:
        validated_query = validate_short_text(query, "query", max_length=_MAX_QUERY_LENGTH)
        if self._provider is None:
            raise SearchUnavailable(
                "Web search isn't configured — set SEARCH_PROVIDER_URL to a SearXNG instance."
            )
        try:
            return self._provider.search(validated_query, max_results=self._max_results)
        except SearchProviderError as exc:
            logger.exception("Search provider failed")
            raise SearchUnavailable(f"Search provider failed: {exc}") from exc
