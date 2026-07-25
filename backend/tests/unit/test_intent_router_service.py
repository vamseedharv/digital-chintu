import pytest

from app.domain.intent import IntentHandler
from app.services.intent_router_service import IntentRouterService


def _handler(name: str, *, matches: bool, response: str = "ok") -> IntentHandler:
    return IntentHandler(name=name, matcher=lambda _text: matches, handle=lambda _text: response)


class TestRegistration:
    def test_registered_intent_names_reflects_registration_order(self) -> None:
        service = IntentRouterService()
        service.register(_handler("first", matches=False))
        service.register(_handler("second", matches=False))

        assert service.registered_intent_names == ["first", "second"]

    def test_starts_with_no_registered_intents(self) -> None:
        service = IntentRouterService()

        assert service.registered_intent_names == []


class TestRoute:
    def test_returns_the_matching_handlers_response(self) -> None:
        service = IntentRouterService()
        service.register(_handler("greeting", matches=True, response="Hello!"))

        result = service.route("hi")

        assert result.recognized is True
        assert result.intent_name == "greeting"
        assert result.response_text == "Hello!"
        assert result.source_text == "hi"

    def test_falls_back_when_nothing_matches(self) -> None:
        service = IntentRouterService()
        service.register(_handler("greeting", matches=False))

        result = service.route("turn on the lights")

        assert result.recognized is False
        assert result.intent_name is None
        assert result.response_text == "I didn't understand that."

    def test_an_empty_registry_falls_back_without_raising(self) -> None:
        service = IntentRouterService()

        result = service.route("anything")

        assert result.recognized is False

    def test_first_registered_match_wins(self) -> None:
        service = IntentRouterService()
        service.register(_handler("first", matches=True, response="from first"))
        service.register(_handler("second", matches=True, response="from second"))

        result = service.route("anything")

        assert result.intent_name == "first"
        assert result.response_text == "from first"

    def test_a_non_matching_handler_is_skipped_in_favor_of_a_later_match(self) -> None:
        service = IntentRouterService()
        service.register(_handler("first", matches=False))
        service.register(_handler("second", matches=True, response="from second"))

        result = service.route("anything")

        assert result.intent_name == "second"

    def test_a_raising_matcher_is_treated_as_no_match_and_does_not_crash(self) -> None:
        def _raising_matcher(_text: str) -> bool:
            raise RuntimeError("boom")

        service = IntentRouterService()
        service.register(
            IntentHandler(name="broken", matcher=_raising_matcher, handle=lambda _t: "unreachable")
        )
        service.register(_handler("fallback_handler", matches=True, response="handled"))

        result = service.route("anything")

        assert result.intent_name == "fallback_handler"
        assert result.response_text == "handled"

    def test_a_raising_handle_returns_a_generic_error_response_without_crashing(self) -> None:
        def _raising_handle(_text: str) -> str:
            raise RuntimeError("boom")

        service = IntentRouterService()
        service.register(
            IntentHandler(name="broken", matcher=lambda _t: True, handle=_raising_handle)
        )

        result = service.route("anything")

        assert result.recognized is True
        assert result.intent_name == "broken"
        assert result.response_text == "Something went wrong handling that request."

    def test_route_passes_the_original_text_to_matcher_and_handler(self) -> None:
        seen_by_matcher = []
        seen_by_handler = []

        def matcher(text: str) -> bool:
            seen_by_matcher.append(text)
            return True

        def handle(text: str) -> str:
            seen_by_handler.append(text)
            return "ok"

        service = IntentRouterService()
        service.register(IntentHandler(name="echo", matcher=matcher, handle=handle))

        service.route("Hello, World!")

        assert seen_by_matcher == ["Hello, World!"]
        assert seen_by_handler == ["Hello, World!"]


@pytest.mark.parametrize("text", ["", "   "])
def test_route_handles_blank_input_without_raising(text: str) -> None:
    service = IntentRouterService()
    service.register(_handler("greeting", matches=False))

    result = service.route(text)

    assert result.recognized is False
