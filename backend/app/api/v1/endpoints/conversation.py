"""The voice-pipeline conversation surface: a read-only WebSocket push of
state/transcript/speak events (the first WebSocket endpoint in this app —
see docs/architecture/04_API_GUIDELINES.md) plus REST introspection.
Push-to-talk stays on `POST /api/v1/wake-word/trigger` (011) for the
server's own microphone — `POST /conversation/listen` below is the
browser-mic counterpart, for a client device (phone, another laptop, ...)
that isn't the machine running this backend. See
docs/features/014_Conversation_UI.md.
"""

from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.core.voice.audio import SAMPLE_RATE_HZ
from app.core.voice.conversation_hub import ConversationHub
from app.core.voice.events import WakeWordEvent, wake_word_events
from app.core.voice.stt_runtime import SttRuntime

router = APIRouter()

# 30s of 16-bit mono PCM at SAMPLE_RATE_HZ — a fixed safety cap on uploaded
# utterances, not a deployment knob (a browser recording longer than this
# is almost certainly a client bug, not a real conversational turn).
_MAX_UPLOAD_BYTES = 30 * SAMPLE_RATE_HZ * 2


class ConversationStatusResponse(BaseModel):
    state: str
    connections: int


class ConversationListenResponse(BaseModel):
    accepted: bool
    reason: str | None


@router.get("/conversation/status", response_model=ConversationStatusResponse)
def get_conversation_status(request: Request) -> ConversationStatusResponse:
    hub: ConversationHub = request.app.state.conversation_hub
    return ConversationStatusResponse(state=hub.state.value, connections=hub.connection_count)


@router.post("/conversation/listen", response_model=ConversationListenResponse)
async def conversation_listen(request: Request) -> ConversationListenResponse:
    """Accepts a browser-captured utterance — raw 16-bit mono PCM at
    SAMPLE_RATE_HZ, no WAV header, no multipart (see
    frontend-dashboard/src/api/micCapture.ts) — and routes it through the
    same STT -> ConversationHub pipeline a local wake/manual trigger uses.
    Always returns 200 for a validly-sized body, mirroring
    /wake-word/trigger's "always works, real state travels over the WS"
    convention; only a malformed body (empty/oversized) is a 4xx."""
    pcm = await request.body()
    if not pcm:
        raise HTTPException(status_code=400, detail="no audio supplied")
    if len(pcm) > _MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="audio exceeds the 30s upload limit")

    stt_runtime: SttRuntime = request.app.state.stt_runtime
    wake_event = WakeWordEvent(
        model=None, confidence=1.0, detected_at=datetime.now(UTC), trigger="browser", audio=None
    )
    # Published unconditionally (even if STT turns out unavailable below) so
    # ConversationHub shows "listening" and, absent a transcript, falls
    # through to its own already-tested "no transcript received" timeout —
    # no ConversationHub changes needed for this new trigger type.
    await wake_word_events.publish(wake_event)

    await stt_runtime.transcribe_uploaded(pcm, wake_event)
    status = stt_runtime.status
    return ConversationListenResponse(accepted=status.available, reason=status.reason)


@router.websocket("/conversation/ws")
async def conversation_ws(websocket: WebSocket) -> None:
    hub: ConversationHub = websocket.app.state.conversation_hub
    await websocket.accept()
    await hub.register(websocket)
    try:
        while True:
            # No client -> server messages are expected (see module
            # docstring) — this just blocks until the client disconnects.
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        hub.unregister(websocket)
