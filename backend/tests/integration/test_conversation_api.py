"""Integration tests for the conversation WebSocket. Mirrors
tests/integration/test_wake_word_api.py's approach: the `voice` extras are
never installed in this venv, so wake-word/STT/TTS are always in their
fail-soft "unavailable" state — this suite proves the WebSocket wiring
(status snapshot on connect, wake-word events forwarded, transcription
events forwarded) works regardless, exactly the condition a real CI/dev
environment without a microphone hits today."""

from datetime import UTC, datetime

import pytest
from fastapi.testclient import TestClient
from starlette.websockets import WebSocketDisconnect

from app.core.voice.events import WakeWordEvent
from app.core.voice.stt_events import TranscriptionEvent, transcription_events
from app.main import create_app
from tests.conftest import make_test_client


def test_status_snapshot_is_sent_on_connect(client: TestClient) -> None:
    # No lifespan has run (see the `client` fixture in tests/conftest.py),
    # so every runtime reports its pre-start default — same as hitting each
    # REST status endpoint directly before startup.
    with client.websocket_connect("/api/v1/ws/conversation") as ws:
        message = ws.receive_json()

    assert message["type"] == "status"
    assert message["wake_word"] == {
        "enabled": False,
        "listening": False,
        "model": None,
        "reason": "wake-word runtime has not started yet",
    }
    assert message["stt"]["enabled"] is False
    assert message["tts"]["enabled"] is False


def test_status_snapshot_reflects_the_real_fail_soft_path_through_the_full_app_lifespan() -> None:
    with (
        make_test_client(create_app()) as client,
        client.websocket_connect("/api/v1/ws/conversation") as ws,
    ):
        message = ws.receive_json()

    assert message["wake_word"]["enabled"] is True
    assert message["wake_word"]["listening"] is False
    assert message["wake_word"]["reason"] is not None
    assert message["stt"]["enabled"] is True
    assert message["stt"]["available"] is False
    assert message["tts"]["enabled"] is True
    assert message["tts"]["available"] is False


def test_wake_word_trigger_is_forwarded_over_the_socket() -> None:
    with (
        make_test_client(create_app()) as client,
        client.websocket_connect("/api/v1/ws/conversation") as ws,
    ):
        ws.receive_json()  # the initial status snapshot

        response = client.post("/api/v1/wake-word/trigger")
        assert response.status_code == 200

        message = ws.receive_json()

    assert message["type"] == "listening_started"
    assert message["trigger"] == "manual"
    assert "detected_at" in message


@pytest.mark.asyncio
async def test_a_transcription_event_is_forwarded_over_the_socket() -> None:
    with (
        make_test_client(create_app()) as client,
        client.websocket_connect("/api/v1/ws/conversation") as ws,
    ):
        ws.receive_json()  # the initial status snapshot

        event = TranscriptionEvent(
            text="what's the weather",
            confidence=0.87,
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

        message = ws.receive_json()

    assert message["type"] == "transcript"
    assert message["text"] == "what's the weather"
    assert message["confidence"] == 0.87
    assert message["trigger"] == "manual"


def test_disconnecting_does_not_crash_a_later_trigger() -> None:
    with make_test_client(create_app()) as client:
        with client.websocket_connect("/api/v1/ws/conversation") as ws:
            ws.receive_json()

        # The socket above is now closed (the `with` block exited). A
        # subsequent trigger must not raise just because a stale connection
        # was left registered — ConversationRuntime._broadcast drops
        # send failures silently.
        response = client.post("/api/v1/wake-word/trigger")
        assert response.status_code == 200


# --- Origin check (040_Web_App) -------------------------------------------


def test_rejects_a_handshake_from_a_disallowed_origin(client: TestClient) -> None:
    # CORSMiddleware doesn't cover WebSocket routes at all — see
    # app/core/ws_origin.py's own module docstring. Default CORS_ORIGINS
    # is "http://localhost:5173", so anything else must be rejected.
    with (
        pytest.raises(WebSocketDisconnect) as exc_info,
        client.websocket_connect(
            "/api/v1/ws/conversation", headers={"origin": "http://evil.example"}
        ),
    ):
        pass

    assert exc_info.value.code == 1008


def test_accepts_a_handshake_from_an_allowed_origin(client: TestClient) -> None:
    with client.websocket_connect(
        "/api/v1/ws/conversation", headers={"origin": "http://localhost:5173"}
    ) as ws:
        message = ws.receive_json()

    assert message["type"] == "status"


def test_accepts_a_handshake_with_no_origin_header_at_all(client: TestClient) -> None:
    # A non-browser client (e.g. a future native app) never sends Origin —
    # see app/core/ws_origin.py's own reasoning for why this must stay
    # allowed. Every other test in this file already exercises this path
    # implicitly (none of them pass an Origin header); this test just
    # makes the intent explicit.
    with client.websocket_connect("/api/v1/ws/conversation") as ws:
        message = ws.receive_json()

    assert message["type"] == "status"


# --- Capability negotiation (052_Cloud_Voice_Endpoints, 052e/052f) ---------

_CAPABILITY_REPORT = {
    "v": 1,
    "type": "capability_report",
    "audio_worklet": True,
    "wasm_simd": True,
    "shared_array_buffer": False,
    "media_recorder": True,
    "opus": True,
    "wants_private": False,
}


def _create_user(client: TestClient, username: str = "alice", password: str = "hunter22") -> None:
    response = client.post(
        "/api/v1/users",
        json={
            "username": username,
            "password": password,
            "display_name": "Alice",
            "avatar_color": "#ff0000",
        },
    )
    assert response.status_code == 201


def test_a_connection_that_never_sends_capability_report_behaves_exactly_as_before() -> None:
    # The documented "connection that never sends this gets exactly
    # today's behavior" contract — status snapshot, then nothing else
    # unless a real wake/transcription event fires. Needs the real app
    # lifespan (make_test_client, not the bare `client` fixture) since a
    # wake-word trigger only reaches this socket via ConversationRuntime's
    # bus subscription, which only exists once `.start()` has run.
    with (
        make_test_client(create_app()) as client,
        client.websocket_connect("/api/v1/ws/conversation") as ws,
    ):
        ws.receive_json()

        response = client.post("/api/v1/wake-word/trigger")
        assert response.status_code == 200

        message = ws.receive_json()

    assert message["type"] == "listening_started"


def test_capability_report_gets_a_session_config_reply(client: TestClient) -> None:
    with client.websocket_connect("/api/v1/ws/conversation") as ws:
        ws.receive_json()  # status snapshot

        ws.send_json(_CAPABILITY_REPORT)
        message = ws.receive_json()

    assert message == {
        "v": 1,
        "type": "session_config",
        "mode": "broadcast",
        "stt_provider": "whisper_cpp",
        "audio_format": {"sample_rate_hz": 16000, "encoding": "pcm16"},
    }


def test_wants_private_without_authentication_falls_back_to_broadcast(client: TestClient) -> None:
    with client.websocket_connect("/api/v1/ws/conversation") as ws:
        ws.receive_json()

        ws.send_json({**_CAPABILITY_REPORT, "wants_private": True})
        message = ws.receive_json()

    assert message["mode"] == "broadcast"


def test_wants_private_with_authentication_grants_private_mode(client: TestClient) -> None:
    _create_user(client)
    client.post("/api/v1/auth/login", json={"username": "alice", "password": "hunter22"})

    with client.websocket_connect("/api/v1/ws/conversation") as ws:
        ws.receive_json()

        ws.send_json({**_CAPABILITY_REPORT, "wants_private": True})
        message = ws.receive_json()

    assert message["mode"] == "private"


def test_garbage_inbound_messages_are_silently_ignored() -> None:
    # Not valid JSON, and separately, valid JSON with no recognized
    # `type` — neither should close the connection or crash the server;
    # a later real trigger must still be forwarded normally. Needs the
    # real app lifespan — see the "never sends capability_report" test
    # above for why.
    with (
        make_test_client(create_app()) as client,
        client.websocket_connect("/api/v1/ws/conversation") as ws,
    ):
        ws.receive_json()

        ws.send_text("not json")
        ws.send_json({"type": "something_else"})

        response = client.post("/api/v1/wake-word/trigger")
        assert response.status_code == 200
        message = ws.receive_json()

    assert message["type"] == "listening_started"
