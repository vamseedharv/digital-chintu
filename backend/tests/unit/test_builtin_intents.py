import re

import pytest

from app.services.builtin_intents import register_builtin_intents
from app.services.intent_router_service import IntentRouterService


def _make_service(app_name: str = "Chintu") -> IntentRouterService:
    service = IntentRouterService()
    register_builtin_intents(service, get_app_name=lambda: app_name)
    return service


def test_registers_exactly_the_documented_built_ins() -> None:
    service = _make_service()

    assert service.registered_intent_names == ["greeting", "what_time_is_it", "who_are_you"]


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
    register_builtin_intents(service, get_app_name=lambda: next(names))

    first = service.route("who are you")
    second = service.route("who are you")

    assert first.response_text == "I'm Chintu, your assistant."
    assert second.response_text == "I'm Jarvis, your assistant."


def test_unrecognized_utterance_falls_back() -> None:
    service = _make_service()

    result = service.route("turn on the living room lights")

    assert result.recognized is False
    assert result.intent_name is None
