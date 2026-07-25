"""Domain-level concepts for web search (034_Search) — framework-
independent, no httpx/Pydantic coupling. See docs/features/034_Search.md.
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class SearchResult:
    title: str
    url: str
    snippet: str


class SearchProviderError(Exception):
    """Raised by a `SearchProvider` implementation when a search request
    fails (network error, bad response, invalid payload). Caught by
    `app/services/search_service.py`, never expected to escape it."""


class SearchProvider(Protocol):
    """A pluggable web-search backend — the interface
    `app/services/search_service.py` depends on, so tests can inject a
    fake implementing this same interface instead of mocking httpx
    directly. The only real implementation today is
    `app/core/search/searxng_provider.py`'s `SearxngSearchProvider`."""

    def search(self, query: str, *, max_results: int) -> list[SearchResult]: ...
