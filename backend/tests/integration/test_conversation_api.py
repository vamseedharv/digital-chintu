"""Integration tests for the conversation WebSocket/status endpoints — the
first WebSocket route in this app. Uses Starlette's real
`TestClient.websocket_connect()` (no extra dependency) and publishes real
events onto the app's actual `wake_word_events`/`transcription_events`
singletons to prove the full wiring, not just ConversationHub in isolation
(see tests/unit/test_conversation_hub.py)."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient

from app.core.voice.events import WakeWordEvent, wake_word_events
from app.core.voice.stt_events import TranscriptionEvent, transcription_events
from app.main import create_app
from tests.conftest import make_test_client


def test_status_reports_the_default_state(client: TestClient) -> None:
    response = client.get("/api/v1/conversation/status")

    assert response.status_code == 200
    assert response.json() == {"state": "idle", "connections": 0}


def test_connecting_receives_the_initial_state(client: TestClient) -> None:
    with client.websocket_connect("/api/v1/conversation/ws") as websocket:
        message = websocket.receive_json()

    assert message == {"type": "state", "state": "idle"}


def test_status_reflects_connected_clients(client: TestClient) -> None:
    with client.websocket_connect("/api/v1/conversation/ws") as websocket:
        websocket.receive_json()  # initial state
        response = client.get("/api/v1/conversation/status")

    assert response.json()["connections"] == 1


@pytest.mark.asyncio
async def test_a_real_turn_flows_through_to_a_connected_websocket_client() -> None:
    # A real end-to-end check that create_app() -> lifespan() ->
    # ConversationHub.start() actually subscribes to the shared event buses
    # — not just that ConversationHub reacts correctly in isolation.
    with (
        make_test_client(create_app()) as client,
        client.websocket_connect("/api/v1/conversation/ws") as websocket,
    ):
        assert websocket.receive_json() == {"type": "state", "state": "idle"}

        wake_event = WakeWordEvent(
            model="hey_jarvis",
            confidence=0.9,
            detected_at=datetime.now(UTC),
            trigger="audio",
            audio=None,
        )
        await wake_word_events.publish(wake_event)
        assert websocket.receive_json() == {"type": "state", "state": "listening"}

        transcription_event = TranscriptionEvent(
            text="turn on the lights",
            confidence=None,
            transcribed_at=datetime.now(UTC),
            wake_event=wake_event,
        )
        await transcription_events.publish(transcription_event)

        assert websocket.receive_json() == {
            "type": "transcript",
            "text": "turn on the lights",
            "trigger": "audio",
        }
        assert websocket.receive_json() == {"type": "state", "state": "speaking"}
        assert websocket.receive_json() == {"type": "speak", "text": "turn on the lights"}
        assert websocket.receive_json() == {"type": "state", "state": "idle"}


def test_openapi_schema_documents_the_conversation_status_endpoint(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/conversation/status" in paths
    assert "get" in paths["/api/v1/conversation/status"]


def test_openapi_schema_documents_the_listen_endpoint(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/conversation/listen" in paths
    assert "post" in paths["/api/v1/conversation/listen"]


def test_listen_rejects_an_empty_body(client: TestClient) -> None:
    response = client.post(
        "/api/v1/conversation/listen",
        content=b"",
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 400


def test_listen_rejects_an_oversized_body(client: TestClient) -> None:
    oversized = b"\x00\x00" * (30 * 16_000 + 1)  # one sample over the 30s cap

    response = client.post(
        "/api/v1/conversation/listen",
        content=oversized,
        headers={"content-type": "application/octet-stream"},
    )

    assert response.status_code == 413


def test_listen_degrades_gracefully_when_stt_is_unavailable() -> None:
    # A real end-to-end check, same real-condition pattern test_stt_api.py
    # uses: pywhispercpp genuinely isn't installed in this venv, so
    # SttRuntime is genuinely unavailable — the endpoint must still accept
    # the upload and report why, not crash, and the WS must still see the
    # "listening" state the WakeWordEvent triggers.
    with (
        make_test_client(create_app()) as client,
        client.websocket_connect("/api/v1/conversation/ws") as websocket,
    ):
        assert websocket.receive_json() == {"type": "state", "state": "idle"}

        response = client.post(
            "/api/v1/conversation/listen",
            content=b"\x00\x00" * 1600,
            headers={"content-type": "application/octet-stream"},
        )

        assert response.status_code == 200
        body = response.json()
        assert body["accepted"] is False
        assert body["reason"] is not None

        assert websocket.receive_json() == {"type": "state", "state": "listening"}
