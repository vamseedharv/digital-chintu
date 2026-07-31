"""Wake-word introspection and the push-to-talk fallback. See
docs/features/011_Wake_Word.md — `POST /trigger` always works regardless of
whether real audio-driven detection is available, by design.

`GET /models/{key}` and `POST /trigger-client` (051_Browser_Wake_Word) let
a browser run the same detection pipeline locally: it downloads the
server's own openWakeWord ONNX files to run in-browser via onnxruntime-web,
then reports a local detection here — never touching the server's own
microphone."""

import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.api.v1.deps import get_settings_service
from app.core.voice.engine import ModelUnavailable, resolve_model_file
from app.core.voice.events import WakeWordEvent
from app.core.voice.runtime import WakeWordRuntime
from app.services.settings_service import SettingsService

router = APIRouter()

ModelKey = Literal["melspectrogram", "embedding", "classifier"]


class WakeWordStatusResponse(BaseModel):
    enabled: bool
    listening: bool
    model: str | None
    reason: str | None


class WakeWordEventResponse(BaseModel):
    model: str | None
    confidence: float
    trigger: str
    detected_at: str


def _to_event_response(event: WakeWordEvent) -> WakeWordEventResponse:
    return WakeWordEventResponse(
        model=event.model,
        confidence=event.confidence,
        trigger=event.trigger,
        detected_at=event.detected_at.isoformat(),
    )


@router.get("/wake-word/status", response_model=WakeWordStatusResponse)
def get_wake_word_status(request: Request) -> WakeWordStatusResponse:
    runtime: WakeWordRuntime = request.app.state.wake_word_runtime
    status = runtime.status
    return WakeWordStatusResponse(
        enabled=status.enabled,
        listening=status.listening,
        model=status.model,
        reason=status.reason,
    )


@router.post("/wake-word/trigger", response_model=WakeWordEventResponse)
async def trigger_wake_word(request: Request) -> WakeWordEventResponse:
    runtime: WakeWordRuntime = request.app.state.wake_word_runtime
    event = await runtime.trigger_manual()
    return _to_event_response(event)


@router.get("/wake-word/models/{key}")
async def get_wake_word_model_file(
    key: ModelKey,
    model: str | None = Query(default=None),
    settings_service: SettingsService = Depends(get_settings_service),
) -> FileResponse:
    """Serves one of openWakeWord's own ONNX model files, so a browser can
    run the identical detection pipeline locally (051_Browser_Wake_Word).
    `model` defaults to the currently effective `wake_word_model` setting
    when omitted — only meaningful for `key="classifier"`, ignored
    otherwise (melspectrogram/embedding are shared across all wake words).
    """
    resolved_model_name = model
    if key == "classifier" and resolved_model_name is None:
        resolved_model_name = settings_service.get_effective_settings().wake_word_model.value
    try:
        path = await asyncio.to_thread(resolve_model_file, key, resolved_model_name)
    except ModelUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    return FileResponse(path, media_type="application/octet-stream")


class TriggerClientRequest(BaseModel):
    model: str | None = None
    confidence: float = Field(ge=0.0, le=1.0, default=1.0)


@router.post("/wake-word/trigger-client", response_model=WakeWordEventResponse)
async def trigger_client_wake_word(
    request: Request, body: TriggerClientRequest
) -> WakeWordEventResponse:
    """Reported by a browser that detected the wake word locally
    (051_Browser_Wake_Word) — always works, never touches the server's own
    microphone. The browser's captured utterance audio arrives separately
    via POST /api/v1/stt/transcribe."""
    runtime: WakeWordRuntime = request.app.state.wake_word_runtime
    event = await runtime.trigger_client(model=body.model, confidence=body.confidence)
    return _to_event_response(event)
