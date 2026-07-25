import pytest

from app.domain.search import SearchProviderError, SearchResult
from app.services.search_service import SearchService, SearchUnavailable


class _FakeProvider:
    def __init__(self, results: list[SearchResult] | None = None, *, raises: bool = False) -> None:
        self._results = results if results is not None else []
        self._raises = raises
        self.last_query: str | None = None
        self.last_max_results: int | None = None

    def search(self, query: str, *, max_results: int) -> list[SearchResult]:
        self.last_query = query
        self.last_max_results = max_results
        if self._raises:
            raise SearchProviderError("boom")
        return self._results


class TestAvailability:
    def test_available_is_false_with_no_provider(self) -> None:
        service = SearchService(None, max_results=5)

        assert service.available is False

    def test_available_is_true_with_a_provider(self) -> None:
        service = SearchService(_FakeProvider(), max_results=5)

        assert service.available is True


class TestSearch:
    def test_search_returns_the_providers_results(self) -> None:
        results = [SearchResult(title="A", url="http://a", snippet="a")]
        service = SearchService(_FakeProvider(results), max_results=5)

        assert service.search("python") == results

    def test_search_passes_the_configured_max_results_to_the_provider(self) -> None:
        provider = _FakeProvider()
        service = SearchService(provider, max_results=7)

        service.search("python")

        assert provider.last_max_results == 7

    def test_search_strips_and_passes_the_query_to_the_provider(self) -> None:
        provider = _FakeProvider()
        service = SearchService(provider, max_results=5)

        service.search("  python asyncio  ")

        assert provider.last_query == "python asyncio"

    def test_search_raises_search_unavailable_when_no_provider_is_configured(self) -> None:
        service = SearchService(None, max_results=5)

        with pytest.raises(SearchUnavailable):
            service.search("python")

    def test_search_raises_search_unavailable_when_the_provider_fails(self) -> None:
        service = SearchService(_FakeProvider(raises=True), max_results=5)

        with pytest.raises(SearchUnavailable):
            service.search("python")

    @pytest.mark.parametrize("query", ["", "   "])
    def test_search_rejects_a_blank_query(self, query: str) -> None:
        service = SearchService(_FakeProvider(), max_results=5)

        with pytest.raises(ValueError, match="query"):
            service.search(query)

    def test_search_rejects_an_overly_long_query(self) -> None:
        service = SearchService(_FakeProvider(), max_results=5)

        with pytest.raises(ValueError, match="query"):
            service.search("x" * 201)

    def test_a_blank_query_is_rejected_even_with_no_provider_configured(self) -> None:
        # Validation happens before availability is checked — a bad
        # request is a bad request regardless of whether search is
        # configured at all.
        service = SearchService(None, max_results=5)

        with pytest.raises(ValueError, match="query"):
            service.search("   ")
