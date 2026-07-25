"""SearXNG-backed web search (034_Search) — calls a configured SearXNG
instance's JSON search API over plain HTTP. See
docs/features/034_Search.md's "Provider decision" for why SearXNG was
chosen (self-hostable, no API key, no paid tier) over DuckDuckGo's
Instant Answer API (considered and rejected) or a commercial
paid/free-tier API (Brave, Bing, etc.).

SearXNG itself is AGPL-3.0-licensed, but this module only ever makes an
HTTP GET request to an independently-run instance (self-hosted, or a
public one an operator trusts) — no SearXNG code is linked, bundled, or
distributed by this repo. That's a fundamentally different relationship
than `core/voice/tts_engine.py`'s piper-tts flag (a real concern because
that *is* an installed Python dependency) — this is the same kind of
non-concern relationship this backend already has with any other external
HTTP API it might call.

`transport` is injectable (defaults to `None`, meaning "use httpx's real
network transport") so tests can pass an `httpx.MockTransport` instead of
hitting a live SearXNG instance — the same "inject a fake instead of the
real thing" precedent `app/core/voice/runtime.py`'s `WakeWordRuntime`
already set for its own `engine`/`audio_source` parameters."""

import httpx

from app.domain.search import SearchProviderError, SearchResult


class SearxngSearchProvider:
    """Implements `app.domain.search.SearchProvider`."""

    def __init__(
        self,
        *,
        base_url: str,
        timeout_seconds: float,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self._base_url = base_url.rstrip("/")
        self._timeout_seconds = timeout_seconds
        self._transport = transport

    def search(self, query: str, *, max_results: int) -> list[SearchResult]:
        try:
            with httpx.Client(timeout=self._timeout_seconds, transport=self._transport) as client:
                response = client.get(
                    f"{self._base_url}/search", params={"q": query, "format": "json"}
                )
                response.raise_for_status()
                payload = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise SearchProviderError(f"SearXNG request failed: {exc}") from exc

        return [
            SearchResult(
                title=str(item.get("title") or ""),
                url=str(item.get("url") or ""),
                snippet=str(item.get("content") or ""),
            )
            for item in payload.get("results", [])[:max_results]
        ]
