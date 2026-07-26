import re
from datetime import UTC, datetime

import pytest

from app.domain.search import SearchProviderError, SearchResult
from app.domain.shopping import ShoppingItem
from app.services.builtin_intents import register_builtin_intents
from app.services.intent_router_service import IntentRouterService
from app.services.search_service import SearchService


class _FakeProvider:
    def __init__(self, results: list[SearchResult] | None = None, *, raises: bool = False) -> None:
        self._results = results if results is not None else []
        self._raises = raises

    def search(self, query: str, *, max_results: int) -> list[SearchResult]:
        if self._raises:
            raise SearchProviderError("boom")
        return self._results


def _fake_shopping_item(name: str) -> ShoppingItem:
    now = datetime(2026, 1, 1, tzinfo=UTC)
    return ShoppingItem(
        id=1, name=name, quantity=None, completed=False, created_at=now, updated_at=now
    )


class _FakeShoppingAdder:
    """Records every call and returns a fake created item — the fake
    counterpart to `_make_add_shopping_item_resolver` (app/main.py), which
    a real test can't easily exercise without a DB session."""

    def __init__(self, *, raises: ValueError | None = None) -> None:
        self.calls: list[str] = []
        self._raises = raises

    def __call__(self, name: str) -> ShoppingItem:
        self.calls.append(name)
        if self._raises:
            raise self._raises
        return _fake_shopping_item(name)


def _make_service(
    app_name: str = "Chintu",
    search_service: SearchService | None = None,
    add_shopping_item: "_FakeShoppingAdder | None" = None,
) -> IntentRouterService:
    service = IntentRouterService()
    resolved_search_service = search_service or SearchService(None, max_results=5)
    resolved_add_shopping_item = add_shopping_item or _FakeShoppingAdder()
    register_builtin_intents(
        service,
        get_app_name=lambda: app_name,
        get_search_service=lambda: resolved_search_service,
        add_shopping_item=resolved_add_shopping_item,
    )
    return service


def test_registers_exactly_the_documented_built_ins() -> None:
    service = _make_service()

    assert service.registered_intent_names == [
        "greeting",
        "what_time_is_it",
        "who_are_you",
        "search",
        "add_to_shopping_list",
    ]


@pytest.mark.parametrize(
    "utterance", ["hello", "Hello!", "hi there", "hey there", "Hey there, assistant"]
)
def test_greeting_matches_and_responds(utterance: str) -> None:
    service = _make_service()

    result = service.route(utterance)

    assert result.recognized is True
    assert result.intent_name == "greeting"
    assert result.response_text == "Hello! How can I help you?"


@pytest.mark.parametrize(
    "utterance",
    ["what time is it", "What time is it?", "what's the time", "can you tell me the current time"],
)
def test_what_time_is_it_matches_and_responds_with_a_formatted_time(utterance: str) -> None:
    service = _make_service()

    result = service.route(utterance)

    assert result.recognized is True
    assert result.intent_name == "what_time_is_it"
    # e.g. "It's 3:45 PM." — no leading zero, AM/PM marker present.
    assert re.fullmatch(r"It's \d{1,2}:\d{2} (AM|PM)\.", result.response_text)


@pytest.mark.parametrize(
    "utterance", ["who are you", "Who are you?", "what is your name", "what's your name"]
)
def test_who_are_you_matches_and_uses_the_current_app_name(utterance: str) -> None:
    service = _make_service(app_name="Jarvis")

    result = service.route(utterance)

    assert result.recognized is True
    assert result.intent_name == "who_are_you"
    assert result.response_text == "I'm Jarvis, your assistant."


def test_who_are_you_resolves_app_name_fresh_on_every_call() -> None:
    names = iter(["Chintu", "Jarvis"])
    service = IntentRouterService()
    register_builtin_intents(
        service,
        get_app_name=lambda: next(names),
        get_search_service=lambda: SearchService(None, max_results=5),
        add_shopping_item=_FakeShoppingAdder(),
    )

    first = service.route("who are you")
    second = service.route("who are you")

    assert first.response_text == "I'm Chintu, your assistant."
    assert second.response_text == "I'm Jarvis, your assistant."


def test_unrecognized_utterance_falls_back() -> None:
    service = _make_service()

    result = service.route("turn on the living room lights")

    assert result.recognized is False
    assert result.intent_name is None


@pytest.mark.parametrize(
    "utterance",
    [
        "search for python asyncio",
        "Search for python asyncio",
        "look up python asyncio",
        "look for python asyncio",
        "google python asyncio",
    ],
)
def test_search_matches_and_returns_the_top_result(utterance: str) -> None:
    provider = _FakeProvider(
        [SearchResult(title="Asyncio docs", url="http://docs.python.org", snippet="Official docs")]
    )
    service = _make_service(search_service=SearchService(provider, max_results=5))

    result = service.route(utterance)

    assert result.recognized is True
    assert result.intent_name == "search"
    assert result.response_text == (
        "Top result for 'python asyncio': Asyncio docs — Official docs"
    )


def test_search_without_a_query_asks_what_to_search_for() -> None:
    service = _make_service(search_service=SearchService(_FakeProvider(), max_results=5))

    result = service.route("search for")

    assert result.recognized is True
    assert result.response_text == "What would you like me to search for?"


def test_search_with_no_results_says_so() -> None:
    service = _make_service(search_service=SearchService(_FakeProvider([]), max_results=5))

    result = service.route("search for asdkfjhaslkdjfh")

    assert result.response_text == "I couldn't find anything for 'asdkfjhaslkdjfh'."


def test_search_when_not_configured_responds_with_a_friendly_message() -> None:
    service = _make_service(search_service=SearchService(None, max_results=5))

    result = service.route("search for python asyncio")

    assert result.recognized is True
    assert "isn't configured" in result.response_text


def test_search_when_the_provider_fails_responds_with_a_friendly_message() -> None:
    service = _make_service(
        search_service=SearchService(_FakeProvider(raises=True), max_results=5)
    )

    result = service.route("search for python asyncio")

    assert result.recognized is True
    assert "failed" in result.response_text


def test_research_does_not_false_match_the_search_intent() -> None:
    # "research" contains "search" as a substring — the search intent's
    # triggers are deliberately "search for"/"look up"/etc., never a bare
    # "search", to avoid this exact false-positive.
    service = _make_service()

    result = service.route("I need to do some research today")

    assert result.intent_name != "search"


def test_search_resolves_the_search_service_fresh_on_every_call() -> None:
    services = iter(
        [
            SearchService(
                _FakeProvider([SearchResult(title="First", url="a", snippet="a")]),
                max_results=5,
            ),
            SearchService(
                _FakeProvider([SearchResult(title="Second", url="b", snippet="b")]),
                max_results=5,
            ),
        ]
    )
    service = IntentRouterService()
    register_builtin_intents(
        service,
        get_app_name=lambda: "Chintu",
        get_search_service=lambda: next(services),
        add_shopping_item=_FakeShoppingAdder(),
    )

    first = service.route("search for a")
    second = service.route("search for b")

    assert "First" in first.response_text
    assert "Second" in second.response_text


class TestAddToShoppingListIntent:
    @pytest.mark.parametrize(
        ("utterance", "expected_item"),
        [
            ("add milk to the shopping list", "milk"),
            ("Add milk to the shopping list", "milk"),
            ("add milk to my shopping list", "milk"),
            ("add milk to shopping list", "milk"),
            ("please add two dozen eggs to the shopping list", "two dozen eggs"),
        ],
    )
    def test_matches_and_adds_the_extracted_item(
        self, utterance: str, expected_item: str
    ) -> None:
        adder = _FakeShoppingAdder()
        service = _make_service(add_shopping_item=adder)

        result = service.route(utterance)

        assert result.recognized is True
        assert result.intent_name == "add_to_shopping_list"
        assert adder.calls == [expected_item]
        assert result.response_text == f"Added '{expected_item}' to the shopping list."

    def test_without_an_item_asks_what_to_add(self) -> None:
        adder = _FakeShoppingAdder()
        service = _make_service(add_shopping_item=adder)

        result = service.route("add to the shopping list")

        assert result.recognized is True
        assert result.response_text == "What would you like to add to the shopping list?"
        assert adder.calls == []

    def test_a_validation_failure_returns_a_friendly_message_not_a_crash(self) -> None:
        adder = _FakeShoppingAdder(raises=ValueError("name must be 200 characters or fewer"))
        service = _make_service(add_shopping_item=adder)

        result = service.route("add " + ("x" * 201) + " to the shopping list")

        assert result.recognized is True
        assert "couldn't add" in result.response_text

    def test_unrelated_shopping_mentions_do_not_false_match(self) -> None:
        # Contains "shopping list" but no "add ... to" shape — must not
        # match (and must not call the adder).
        adder = _FakeShoppingAdder()
        service = _make_service(add_shopping_item=adder)

        result = service.route("what's on my shopping list")

        assert result.intent_name != "add_to_shopping_list"
        assert adder.calls == []
