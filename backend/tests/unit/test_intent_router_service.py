import pytest

from app.domain.intent import IntentHandler
from app.domain.session_memory import DEFAULT_SESSION_ID
from app.services.intent_router_service import IntentRouterService
from app.services.session_memory_service import SessionMemoryService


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


class TestSessionMemoryIntegration:
    """016_Session_Memory: `route()` records into an injected
    `SessionMemoryService` after every call. Without one, behavior is
    unchanged from 015 — proven by every test above, none of which pass
    `session_memory`."""

    def test_without_session_memory_route_behaves_exactly_as_before(self) -> None:
        service = IntentRouterService()
        service.register(_handler("greeting", matches=True, response="Hello!"))

        result = service.route("hi")

        assert result.recognized is True
        assert result.response_text == "Hello!"

    def test_a_matched_route_is_recorded_in_session_memory(self) -> None:
        session_memory = SessionMemoryService()
        service = IntentRouterService(session_memory=session_memory)
        service.register(_handler("greeting", matches=True, response="Hello!"))

        service.route("hi")

        turns = session_memory.get_recent_turns(DEFAULT_SESSION_ID)
        assert len(turns) == 1
        assert turns[0].utterance == "hi"
        assert turns[0].recognized is True
        assert turns[0].intent_name == "greeting"
        assert turns[0].response_text == "Hello!"
        assert session_memory.get_active_intent(DEFAULT_SESSION_ID) == "greeting"

    def test_an_unmatched_route_is_also_recorded(self) -> None:
        session_memory = SessionMemoryService()
        service = IntentRouterService(session_memory=session_memory)
        service.register(_handler("greeting", matches=False))

        service.route("turn on the lights")

        turns = session_memory.get_recent_turns(DEFAULT_SESSION_ID)
        assert len(turns) == 1
        assert turns[0].recognized is False
        assert turns[0].intent_name is None
        assert session_memory.get_active_intent(DEFAULT_SESSION_ID) is None

    def test_a_raising_handler_is_recorded_with_its_fallback_response(self) -> None:
        def _raising_handle(_text: str) -> str:
            raise RuntimeError("boom")

        session_memory = SessionMemoryService()
        service = IntentRouterService(session_memory=session_memory)
        service.register(
            IntentHandler(name="broken", matcher=lambda _t: True, handle=_raising_handle)
        )

        service.route("anything")

        turns = session_memory.get_recent_turns(DEFAULT_SESSION_ID)
        assert turns[0].recognized is True
        assert turns[0].intent_name == "broken"
        assert turns[0].response_text == "Something went wrong handling that request."

    def test_route_defaults_to_the_default_session(self) -> None:
        session_memory = SessionMemoryService()
        service = IntentRouterService(session_memory=session_memory)
        service.register(_handler("greeting", matches=True))

        service.route("hi")

        assert len(session_memory.get_recent_turns(DEFAULT_SESSION_ID)) == 1

    def test_different_session_ids_are_tracked_independently(self) -> None:
        session_memory = SessionMemoryService()
        service = IntentRouterService(session_memory=session_memory)
        service.register(_handler("greeting", matches=True))

        service.route("hi", session_id="alice")
        service.route("hi", session_id="bob")

        assert len(session_memory.get_recent_turns("alice")) == 1
        assert len(session_memory.get_recent_turns("bob")) == 1
        assert session_memory.get_recent_turns(DEFAULT_SESSION_ID) == []
