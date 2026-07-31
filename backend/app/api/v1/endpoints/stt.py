"""Speech-to-text introspection, plus `POST /transcribe`
(051_Browser_Wake_Word) — the one exception to "STT is driven purely by the
wake-word handoff": a browser that detected the wake word itself has no
server-mic audio for SttRuntime to capture, so it uploads what it captured
directly instead. See docs/features/012_Speech_To_Text.md and
docs/features/051_Browser_Wake_Word.md."""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Query, Request
from pydantic import BaseModel

from app.core.voice.audio import SAMPLE_RATE_HZ
from app.core.voice.events import WakeWordEvent
from app.core.voice.stt_engine import SttBusy, TranscriptionUnavailable
from app.core.voice.stt_runtime import SttRuntime

router = APIRouter()

# Generous upper bound on an uploaded utterance: the longest a server-mic
# capture would ever record (`stt_utterance_seconds`'s max, 30s) at
# 16kHz mono 16-bit, times a 2x safety margin for browser-side timing slop.
_MAX_UPLOAD_BYTES = 30 * SAMPLE_RATE_HZ * 2 * 2


class SttStatusResponse(BaseModel):
    enabled: bool
    available: bool
    model: str | None
    reason: str | None
    last_transcription: str | None
    last_transcribed_at: str | None


@router.get("/stt/status", response_model=SttStatusResponse)
def get_stt_status(request: Request) -> SttStatusResponse:
    runtime: SttRuntime = request.app.state.stt_runtime
    status = runtime.status
    return SttStatusResponse(
        enabled=status.enabled,
        available=status.available,
        model=status.model,
        reason=status.reason,
        last_transcription=status.last_transcription,
        last_transcribed_at=(
            status.last_transcribed_at.isoformat() if status.last_transcribed_at else None
        ),
    )


class TranscribeResponse(BaseModel):
    text: str | None


@router.post("/stt/transcribe", response_model=TranscribeResponse)
async def transcribe_uploaded_audio(
    request: Request,
    model: str | None = None,
    confidence: float = Query(ge=0.0, le=1.0, default=1.0),
) -> TranscribeResponse:
    """Transcribes a browser-captured utterance (051_Browser_Wake_Word).
    Body: raw PCM16 mono `SAMPLE_RATE_HZ` bytes (Content-Type:
    application/octet-stream) — exactly what `SttEngine.transcribe()`
    already expects, no WAV wrapping needed client-side. `model`/
    `confidence` describe the browser's own wake-word detection, carried
    through to the `WakeWordEvent` attached to the resulting
    `TranscriptionEvent` broadcast over the conversation WebSocket."""
    pcm = await request.body()
    if len(pcm) > _MAX_UPLOAD_BYTES:
        raise HTTPException(
            status_code=413, detail="uploaded audio exceeds the maximum utterance size"
        )

    runtime: SttRuntime = request.app.state.stt_runtime
    wake_event = WakeWordEvent(
        model=model,
        confidence=confidence,
        detected_at=datetime.now(UTC),
        trigger="browser",
        audio=None,
    )
    try:
        text = await runtime.transcribe_audio(pcm, wake_event)
    except TranscriptionUnavailable as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except SttBusy as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc
    return TranscribeResponse(text=text)
