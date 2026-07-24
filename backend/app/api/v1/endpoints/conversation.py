"""The conversation surface's real-time channel: pushes wake-word/STT
pipeline state to connected clients over a WebSocket, per
`docs/architecture/04_API_GUIDELINES.md`'s "register alongside REST routes
under api/v1/" convention (this is that guideline's first real use). No
client -> server messages are expected today — voice-pipeline actions stay
on the existing REST surface (`POST /api/v1/wake-word/trigger`,
`POST /api/v1/tts/speak`); this socket only ever pushes. See
docs/features/014_Conversation_UI.md."""

import logging

from fastapi import APIRouter, WebSocket, WebSocketDisconnect

from app.core.voice.conversation import ConversationRuntime
from app.core.voice.runtime import WakeWordRuntime
from app.core.voice.stt_runtime import SttRuntime
from app.core.voice.tts_runtime import TtsRuntime

logger = logging.getLogger(__name__)

router = APIRouter()


def _status_snapshot(
    wake_word_runtime: WakeWordRuntime, stt_runtime: SttRuntime, tts_runtime: TtsRuntime
) -> dict[str, object]:
    wake_word = wake_word_runtime.status
    stt = stt_runtime.status
    tts = tts_runtime.status
    return {
        "type": "status",
        "wake_word": {
            "enabled": wake_word.enabled,
            "listening": wake_word.listening,
            "model": wake_word.model,
            "reason": wake_word.reason,
        },
        "stt": {
            "enabled": stt.enabled,
            "available": stt.available,
            "model": stt.model,
            "reason": stt.reason,
        },
        "tts": {
            "enabled": tts.enabled,
            "available": tts.available,
            "voice": tts.voice,
            "reason": tts.reason,
        },
    }


@router.websocket("/ws/conversation")
async def conversation_ws(websocket: WebSocket) -> None:
    runtime: ConversationRuntime = websocket.app.state.conversation_runtime
    wake_word_runtime: WakeWordRuntime = websocket.app.state.wake_word_runtime
    stt_runtime: SttRuntime = websocket.app.state.stt_runtime
    tts_runtime: TtsRuntime = websocket.app.state.tts_runtime

    await websocket.accept()
    runtime.connect(websocket)
    try:
        await websocket.send_json(_status_snapshot(wake_word_runtime, stt_runtime, tts_runtime))
        # No inbound messages are expected — this call just blocks until the
        # client disconnects, which is how Starlette surfaces that here.
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        runtime.disconnect(websocket)
