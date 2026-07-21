"""The voice-pipeline conversation surface: a read-only WebSocket push of
state/transcript/speak events (the first WebSocket endpoint in this app —
see docs/architecture/04_API_GUIDELINES.md) plus REST introspection.
Push-to-talk stays on `POST /api/v1/wake-word/trigger` (011) — no
duplicate control channel here. See docs/features/014_Conversation_UI.md.
"""

from fastapi import APIRouter, Request, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.core.voice.conversation_hub import ConversationHub

router = APIRouter()


class ConversationStatusResponse(BaseModel):
    state: str
    connections: int


@router.get("/conversation/status", response_model=ConversationStatusResponse)
def get_conversation_status(request: Request) -> ConversationStatusResponse:
    hub: ConversationHub = request.app.state.conversation_hub
    return ConversationStatusResponse(state=hub.state.value, connections=hub.connection_count)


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
