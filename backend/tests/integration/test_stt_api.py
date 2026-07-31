"""Integration tests for the STT status endpoint. Historically the `voice`
extras were never installed in this dev/CI venv, making "not installed"
the real, exercised condition rather than a simulated one — as of
051_Browser_Wake_Word that's no longer true for this venv (it has the full
extra installed), so tests that need the fail-soft path force it
deterministically via sys.modules instead. No dedicated trigger endpoint
for the bus-driven path exists — POST /api/v1/wake-word/trigger is what
drives STT (see docs/features/012_Speech_To_Text.md), verified here via
the OpenAPI schema and the fact it still returns 200 with SttRuntime wired
into the app. POST /api/v1/stt/transcribe (051_Browser_Wake_Word) is the
one exception — see its own tests below."""

import sys

import pytest
from fastapi.testclient import TestClient

from app.core.voice.stt_runtime import SttRuntime
from app.main import create_app
from tests.conftest import make_test_client


class _FakeEngine:
    def __init__(self, text: str = "turn on the lights") -> None:
        self.text = text

    def transcribe(self, pcm: bytes) -> str:
        return self.text


def test_status_reports_the_pre_start_default_without_the_app_lifespan_having_run(
    client: TestClient,
) -> None:
    response = client.get("/api/v1/stt/status")

    assert response.status_code == 200
    assert response.json() == {
        "enabled": False,
        "available": False,
        "model": None,
        "reason": "STT runtime has not started yet",
        "last_transcription": None,
        "last_transcribed_at": None,
    }


def test_status_reflects_the_real_fail_soft_path_through_the_full_app_lifespan(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A real end-to-end check that create_app() -> lifespan() -> SettingsService
    # -> SttRuntime.start() are wired together correctly — not just that
    # SttRuntime itself degrades gracefully in isolation (see
    # tests/unit/test_stt_runtime.py). stt_enabled defaults to True (fresh,
    # empty settings DB); pywhispercpp is forced unavailable (see module
    # docstring) to exercise the fail-soft path deterministically.
    monkeypatch.setitem(sys.modules, "pywhispercpp", None)
    monkeypatch.setitem(sys.modules, "pywhispercpp.model", None)
    with make_test_client(create_app()) as client:
        response = client.get("/api/v1/stt/status")

    assert response.status_code == 200
    body = response.json()
    assert body["enabled"] is True
    assert body["available"] is False
    assert body["model"] is None
    assert body["reason"] is not None
    assert body["reason"] != "STT runtime has not started yet"


def test_wake_word_trigger_still_works_with_stt_wired_into_the_app(client: TestClient) -> None:
    # SttRuntime being unavailable (no `voice` extras) must not break the
    # wake-word endpoint it subscribes to.
    response = client.post("/api/v1/wake-word/trigger")

    assert response.status_code == 200


def test_openapi_schema_documents_the_stt_endpoint(client: TestClient) -> None:
    response = client.get("/openapi.json")

    assert response.status_code == 200
    paths = response.json()["paths"]
    assert "/api/v1/stt/status" in paths
    assert "get" in paths["/api/v1/stt/status"]
    assert "/api/v1/stt/transcribe" in paths
    assert "post" in paths["/api/v1/stt/transcribe"]


def test_transcribe_fails_soft_when_stt_is_not_available(client: TestClient) -> None:
    # 051_Browser_Wake_Word: the real, exercised CI condition (see module
    # docstring) — pywhispercpp genuinely isn't installed, so SttRuntime
    # was never started/available, exactly like /stt/status's own
    # pre-lifespan-default test above.
    response = client.post("/api/v1/stt/transcribe", content=b"\x00\x01" * 100)

    assert response.status_code == 503


def test_transcribe_rejects_an_oversized_upload(client: TestClient) -> None:
    oversized = b"\x00" * (30 * 16_000 * 2 * 2 + 1)

    response = client.post("/api/v1/stt/transcribe", content=oversized)

    assert response.status_code == 413


@pytest.mark.asyncio
async def test_transcribe_returns_a_transcript_when_stt_is_available() -> None:
    # Deliberately a bare TestClient(app), never entered as `with ...:` —
    # same reasoning as the `client` fixture (see tests/conftest.py):
    # entering the real ASGI lifespan here would run SettingsService
    # against the real backend/data/chintu.db, which this test must never
    # touch. app.state.stt_runtime is started directly instead of via
    # lifespan — `start()` is what actually populates `_engine`/
    # `_available` from the constructor's injected fake.
    app = create_app()
    runtime = SttRuntime(
        utterance_seconds=1.0,
        engine=_FakeEngine(text="turn on the lights"),  # type: ignore[arg-type]
    )
    await runtime.start(enabled=True, model_name="fake")
    app.state.stt_runtime = runtime
    client = TestClient(app)

    response = client.post(
        "/api/v1/stt/transcribe",
        params={"model": "hey_jarvis", "confidence": 0.9},
        content=b"\x00\x01" * 100,
    )

    assert response.status_code == 200
    assert response.json() == {"text": "turn on the lights"}


@pytest.mark.asyncio
async def test_transcribe_publishes_a_transcription_event_through_the_real_app() -> None:
    from app.core.voice.stt_events import TranscriptionEvent, transcription_events

    app = create_app()
    runtime = SttRuntime(
        utterance_seconds=1.0,
        engine=_FakeEngine(text="hello there"),  # type: ignore[arg-type]
    )
    await runtime.start(enabled=True, model_name="fake")
    app.state.stt_runtime = runtime
    client = TestClient(app)

    received: list[TranscriptionEvent] = []

    async def listener(event: TranscriptionEvent) -> None:
        received.append(event)

    transcription_events.subscribe(listener)
    try:
        response = client.post("/api/v1/stt/transcribe", content=b"\x00\x01" * 100)
    finally:
        transcription_events.unsubscribe(listener)

    assert response.status_code == 200
    assert len(received) == 1
    assert received[0].text == "hello there"
    assert received[0].wake_event.trigger == "browser"


@pytest.mark.asyncio
async def test_transcribe_reports_busy_on_a_concurrent_request() -> None:
    app = create_app()
    runtime = SttRuntime(utterance_seconds=1.0, engine=_FakeEngine())  # type: ignore[arg-type]
    await runtime.start(enabled=True, model_name="fake")
    app.state.stt_runtime = runtime
    # Simulate an in-flight capture/transcription without needing real
    # concurrency in this synchronous TestClient test.
    runtime._capturing = True  # noqa: SLF001 - simplest way to exercise the guard
    client = TestClient(app)

    response = client.post("/api/v1/stt/transcribe", content=b"\x00\x01" * 100)

    assert response.status_code == 409
