"""The conversation surface's real-time channel: pushes wake-word/STT
pipeline state to connected clients over a WebSocket, per
`docs/architecture/04_API_GUIDELINES.md`'s "register alongside REST routes
under api/v1/" convention (this is that guideline's first real use). See
docs/features/014_Conversation_UI.md.

`040_Web_App` adds an `Origin` check (`app/core/ws_origin.py`) before
accepting the handshake — `CORSMiddleware` doesn't cover WebSocket
routes, so this was otherwise reachable from any origin regardless of
`CORS_ORIGINS`.

`052_Cloud_Voice_Endpoints` (`052e`/`052f`) adds one optional inbound
message type on top of the original receive-only design: a
`capability_report` (see `docs/architecture/04_API_GUIDELINES.md`'s
"bidirectional capability negotiation" section) gets a `session_config`
reply, handled by a per-connection `VoiceSessionManager`. A connection
that never sends this — every client before `052f`, and every client that
doesn't care about capability negotiation — gets exactly the original
behavior: the loop below just blocks on `receive_text()` until disconnect.
Any other inbound text (unparseable JSON, an unrecognized `type`) is
silently ignored rather than closing the connection, the same tolerant
posture the original "no client -> server messages are expected" design
already had for garbage input."""

import json
import logging

from fastapi import APIRouter, Depends, WebSocket, WebSocketDisconnect

from app.api.v1.deps import get_current_websocket_user
from app.core.config import get_settings
from app.core.voice.conversation import ConversationRuntime
from app.core.voice.runtime import WakeWordRuntime
from app.core.voice.session_manager import VoiceSessionManager
from app.core.voice.stt_runtime import SttRuntime
from app.core.voice.tts_runtime import TtsRuntime
from app.core.ws_origin import is_allowed_ws_origin
from app.domain.users import User
from app.domain.voice_session import CapabilityReport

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


async def _handle_inbound_message(
    raw: str,
    *,
    websocket: WebSocket,
    session_manager: VoiceSessionManager,
    current_user: User | None,
) -> None:
    try:
        data = json.loads(raw)
    except ValueError:
        return
    if not isinstance(data, dict) or data.get("type") != "capability_report":
        return
    report = CapabilityReport.from_message(data)
    authenticated_user_id = current_user.id if current_user is not None else None
    config = session_manager.negotiate(report, authenticated_user_id=authenticated_user_id)
    await websocket.send_json(config.to_dict())


@router.websocket("/ws/conversation")
async def conversation_ws(
    websocket: WebSocket,
    current_user: User | None = Depends(get_current_websocket_user),
) -> None:
    if not is_allowed_ws_origin(websocket.headers.get("origin"), get_settings().cors_origins_list):
        await websocket.close(code=1008)
        return

    runtime: ConversationRuntime = websocket.app.state.conversation_runtime
    wake_word_runtime: WakeWordRuntime = websocket.app.state.wake_word_runtime
    stt_runtime: SttRuntime = websocket.app.state.stt_runtime
    tts_runtime: TtsRuntime = websocket.app.state.tts_runtime
    # Fresh per connection — never shared, never touches wake_word_events/
    # transcription_events (see VoiceSessionManager's own docstring).
    session_manager = VoiceSessionManager()

    await websocket.accept()
    runtime.connect(websocket)
    try:
        await websocket.send_json(_status_snapshot(wake_word_runtime, stt_runtime, tts_runtime))
        while True:
            raw = await websocket.receive_text()
            await _handle_inbound_message(
                raw, websocket=websocket, session_manager=session_manager, current_user=current_user
            )
    except WebSocketDisconnect:
        pass
    finally:
        runtime.disconnect(websocket)
