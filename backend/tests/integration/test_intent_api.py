"""Integration tests for intent routing. `POST /api/v1/intent/route` is
this router's text-input fallback path (see docs/features/015_Intent_Router.md)
— it needs no STT/`voice` extras, so every test here runs the same
regardless of whether those are installed. The event-bus path (real STT
transcripts) is proven separately, through the real app lifespan, publishing
directly to the shared `transcription_events` singleton the same way
tests/integration/test_wake_word_api.py already proves `wake_word_events`
forwarding — see test_a_transcription_event_is_routed_through_the_real_app
below."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.intent.events import IntentRoutedEvent, intent_events
from app.core.voice.events import WakeWordEvent
from app.core.voice.stt_events import TranscriptionEvent, transcription_events
from app.domain.session_memory import DEFAULT_SESSION_ID
from app.main import create_app
from tests.conftest import make_test_client


def test_status_lists_the_built_in_and_plugin_contributed_intents(client: TestClient) -> None:
    # The default `client` fixture's real PLUGINS_DIR (repo-root plugins/)
    # includes home-assistant (042_Device_Control), whose
    # register_intents() contributes two more intents alongside the five
    # built-in ones — see plugins/home-assistant/intents.py.
    response = client.get("/api/v1/intent/status")

    assert response.status_code == 200
    assert response.json() == {
        "registered_intents": [
            "greeting",
            "what_time_is_it",
            "who_are_you",
            "search",
            "add_to_shopping_list",
            "home_assistant_turn_on",
            "home_assistant_turn_off",
        ]
    }


def test_route_recognizes_a_built_in_intent(client: TestClient) -> None:
    response = client.post("/api/v1/intent/route", json={"text": "hello"})

    assert response.status_code == 200
    body = response.json()
    assert body["recognized"] is True
    assert body["intent"] == "greeting"
    assert body["response"] == "Hello! How can I help you?"


def test_route_falls_back_for_an_unrecognized_utterance(client: TestClient) -> None:
    # Deliberately gibberish — not just "not a built-in intent" but not
    # matched by any real plugin-contributed intent either (e.g.
    # 042_Device_Control's "turn on/off the lights" — see
    # test_status_lists_the_built_in_and_plugin_contributed_intents).
    response = client.post("/api/v1/intent/route", json={"text": "zorp flimble wexnar"})

    assert response.status_code == 200
    body = response.json()
    assert body["recognized"] is False
    assert body["intent"] is None
    assert body["response"] == "I didn't understand that."


def test_who_are_you_reflects_the_current_app_name(client: TestClient) -> None:
    client.patch("/api/v1/settings", json={"app_name": "Jarvis"})

    response = client.post("/api/v1/intent/route", json={"text": "who are you"})

    assert response.status_code == 200
    assert response.json()["response"] == "I'm Jarvis, your assistant."


def test_route_rejects_blank_text(client: TestClient) -> None:
    response = client.post("/api/v1/intent/route", json={"text": "   "})

    assert response.status_code == 422


def test_route_rejects_overly_long_text(client: TestClient) -> None:
    response = client.post("/api/v1/intent/route", json={"text": "x" * 501})

    assert response.status_code == 422


def test_route_records_the_turn_in_the_default_session(client: TestClient) -> None:
    # 016_Session_Memory: the app's real, process-wide SessionMemoryService
    # (constructed in create_app(), same object the client fixture's app
    # already holds — no lifespan needed for this, see main.py).
    response = client.post("/api/v1/intent/route", json={"text": "hello"})
    assert response.status_code == 200

    session_memory = client.app.state.session_memory_service  # type: ignore[attr-defined]
    turns = session_memory.get_recent_turns(DEFAULT_SESSION_ID)
    assert len(turns) == 1
    assert turns[0].utterance == "hello"
    assert turns[0].intent_name == "greeting"
    assert session_memory.get_active_intent(DEFAULT_SESSION_ID) == "greeting"


def test_route_threads_an_explicit_session_id(client: TestClient) -> None:
    client.post("/api/v1/intent/route", json={"text": "hello", "session_id": "alice"})
    client.post("/api/v1/intent/route", json={"text": "what time is it", "session_id": "bob"})

    session_memory = client.app.state.session_memory_service  # type: ignore[attr-defined]
    assert len(session_memory.get_recent_turns("alice")) == 1
    assert session_memory.get_active_intent("alice") == "greeting"
    assert len(session_memory.get_recent_turns("bob")) == 1
    assert session_memory.get_active_intent("bob") == "what_time_is_it"
    assert session_memory.get_recent_turns(DEFAULT_SESSION_ID) == []


def test_route_rejects_a_blank_session_id(client: TestClient) -> None:
    response = client.post(
        "/api/v1/intent/route", json={"text": "hello", "session_id": "   "}
    )

    assert response.status_code == 422


def test_openapi_schema_documents_the_intent_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/intent/route" in paths
    assert "post" in paths["/api/v1/intent/route"]
    assert "/api/v1/intent/status" in paths
    assert "get" in paths["/api/v1/intent/status"]


@pytest.mark.asyncio
async def test_a_transcription_event_is_routed_through_the_real_app() -> None:
    # Proves the *other* input path (see this file's own docstring): a
    # TranscriptionEvent published on the real, process-wide
    # transcription_events bus — exactly what SttRuntime publishes after a
    # real wake+transcribe cycle — is routed by the app's real
    # IntentRouterRuntime, wired up via the full create_app()/lifespan()
    # path, not a fake one.
    received: list[IntentRoutedEvent] = []

    async def listener(event: IntentRoutedEvent) -> None:
        received.append(event)

    app = create_app()
    with make_test_client(app):
        intent_events.subscribe(listener)
        try:
            event = TranscriptionEvent(
                text="hello",
                confidence=0.9,
                transcribed_at=datetime.now(UTC),
                wake_event=WakeWordEvent(
                    model=None,
                    confidence=1.0,
                    detected_at=datetime.now(UTC),
                    trigger="manual",
                    audio=None,
                ),
            )
            await transcription_events.publish(event)
        finally:
            intent_events.unsubscribe(listener)

    assert len(received) == 1
    assert received[0].recognized is True
    assert received[0].intent_name == "greeting"
    assert received[0].transcription_event is event

    # 016_Session_Memory: the event-bus path never passes a session_id, so
    # it lands in the same DEFAULT_SESSION_ID the voice pipeline's one
    # ambient conversation always uses (see IntentRouterService's own
    # docstring for why).
    session_memory = app.state.session_memory_service
    turns = session_memory.get_recent_turns(DEFAULT_SESSION_ID)
    assert len(turns) == 1
    assert turns[0].utterance == "hello"
    assert turns[0].intent_name == "greeting"
