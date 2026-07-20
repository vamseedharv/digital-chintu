"""Integration tests for the TTS status/speak endpoints. The `voice`
extras are never installed in this venv (see backend/pyproject.toml) —
that's the real, exercised CI condition for the unavailable-path tests.
The success-path test injects a fake engine directly into the real app's
TtsRuntime so the full HTTP round-trip (status code, content-type, valid
WAV bytes) is exercised without needing piper-tts or real synthesis."""

import wave
from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient

from app.core.voice.tts_runtime import TtsRuntime
from app.main import create_app
from tests.conftest import make_test_client

_FIXTURE_WAV_BYTES = (
    Path(__file__).parent.parent / "fixtures" / "sample_utterance.wav"
).read_bytes()


class _FakeEngine:
    def synthesize(self, text: str) -> bytes:
        return _FIXTURE_WAV_BYTES


def test_status_reports_the_pre_start_default_without_the_app_lifespan_having_run(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/tts/status")

    assert response.status_code == 200
    assert response.json() == {
        "enabled": False,
        "available": False,
        "voice": None,
        "reason": "TTS runtime has not started yet",
    }


def test_status_reflects_the_real_fail_soft_path_through_the_full_app_lifespan() -> None:
    # A real end-to-end check that create_app() -> lifespan() -> SettingsService
    # -> TtsRuntime.start() are wired together correctly — not just that
    # TtsRuntime itself degrades gracefully in isolation (see
    # tests/unit/test_tts_runtime.py). tts_enabled defaults to True (fresh,
    # empty settings DB), and piper-tts genuinely isn't installed, so this
    # exercises the real "not installed" path.
    with make_test_client(create_app()) as client:
        response = client.get("/api/v1/tts/status")

    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["available"] is False
    assert body["voice"] is None
    assert body["reason"] is not None
    assert body["reason"] != "TTS runtime has not started yet"


def test_speak_returns_503_when_unavailable(client: TestClient) -> None:
    response = client.post("/api/v1/tts/speak", json={"text": "hello"})

    assert response.status_code == 503


def test_speak_rejects_blank_text(client: TestClient) -> None:
    response = client.post("/api/v1/tts/speak", json={"text": "   "})

    assert response.status_code == 422


def test_speak_rejects_overly_long_text(client: TestClient) -> None:
    response = client.post("/api/v1/tts/speak", json={"text": "x" * 1001})

    assert response.status_code == 422


def test_speak_returns_valid_wav_audio_when_available() -> None:
    # Inject a fake engine directly into the real app's TtsRuntime — the
    # full HTTP round-trip proves the endpoint wiring, not just the runtime.
    app = create_app()
    app.state.tts_runtime = TtsRuntime(models_dir="", engine=_FakeEngine())  # type: ignore[arg-type]

    with make_test_client(app) as client:
        response = client.post("/api/v1/tts/speak", json={"text": "turn on the lights"})

    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/wav"
    with wave.open(BytesIO(response.content), "rb") as wav_file:
        assert wav_file.getnchannels() == 1
        assert wav_file.getnframes() > 0


def test_openapi_schema_documents_the_tts_endpoints(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/tts/status" in paths
    assert "get" in paths["/api/v1/tts/status"]
    assert "/api/v1/tts/speak" in paths
    assert "post" in paths["/api/v1/tts/speak"]
