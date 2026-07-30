"""In-app notification center (029_Notifications): REST history surface
(list/mark-read/mark-all-read/delete/clear) plus a `/ws/notifications`
WebSocket that pushes each newly recorded notification live, per
`docs/architecture/04_API_GUIDELINES.md`'s "register alongside REST
routes under api/v1/" convention (the same one `014_Conversation_UI`
established for its own WebSocket). No client -> server messages are
expected on the socket — it only ever pushes, same as `/ws/conversation`.
See docs/features/029_Notifications.md.

`038_Mobile_API` added `/notifications/devices` — a mobile push-token
registry, the "hook point" a future push-delivery feature would read
from (see app/domain/push_devices.py's own docstring). Deliberately
unauthenticated, same as every other endpoint in this router and the
`/ws/notifications` socket above — a client registering its own push
token is analogous to subscribing to the WebSocket, not a sensitive
write operation.

`040_Web_App` adds an `Origin` check (`app/core/ws_origin.py`) before
accepting the `/ws/notifications` handshake — same reasoning as
`/ws/conversation`'s own (see app/api/v1/endpoints/conversation.py).
"""

import logging

from fastapi import APIRouter, Depends, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel

from app.api.v1.deps import get_notification_service, get_push_device_service
from app.core.config import get_settings
from app.core.notifications.broadcaster import NotificationBroadcaster
from app.core.ws_origin import is_allowed_ws_origin
from app.domain.notifications import NotificationRecord
from app.domain.push_devices import PushPlatform
from app.services.notification_service import NotificationService
from app.services.push_device_service import PushDeviceService

logger = logging.getLogger(__name__)

router = APIRouter()


class NotificationResponse(BaseModel):
    id: int
    title: str
    body: str
    source: str
    created_at: str
    read_at: str | None
    read: bool


class NotificationListResponse(BaseModel):
    notifications: list[NotificationResponse]
    unread_count: int


class NotificationMarkReadRequest(BaseModel):
    read: bool = True


class PushDeviceRegisterRequest(BaseModel):
    push_token: str
    platform: PushPlatform


class PushDeviceResponse(BaseModel):
    push_token: str
    platform: PushPlatform
    created_at: str


def _to_response(record: NotificationRecord) -> NotificationResponse:
    return NotificationResponse(
        id=record.id,
        title=record.title,
        body=record.body,
        source=record.source,
        created_at=record.created_at.isoformat(),
        read_at=record.read_at.isoformat() if record.read_at is not None else None,
        read=record.read,
    )


@router.get("/notifications", response_model=NotificationListResponse)
def list_notifications(
    service: NotificationService = Depends(get_notification_service),
) -> NotificationListResponse:
    notifications = service.list_notifications()
    return NotificationListResponse(
        notifications=[_to_response(n) for n in notifications],
        unread_count=service.get_unread_count(),
    )


@router.post("/notifications/devices", response_model=PushDeviceResponse, status_code=201)
def register_push_device(
    body: PushDeviceRegisterRequest,
    service: PushDeviceService = Depends(get_push_device_service),
) -> PushDeviceResponse:
    try:
        device = service.register(body.push_token, platform=body.platform)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return PushDeviceResponse(
        push_token=device.push_token,
        platform=device.platform,
        created_at=device.created_at.isoformat(),
    )


@router.delete("/notifications/devices", status_code=204, response_model=None)
def unregister_push_device(
    push_token: str,
    service: PushDeviceService = Depends(get_push_device_service),
) -> None:
    # Idempotent, same "always succeed regardless of prior state"
    # posture app/api/v1/endpoints/admin.py's own logout endpoint
    # already established — a mobile client unregistering on sign-out/
    # uninstall shouldn't have to first check whether it's still
    # registered.
    service.unregister(push_token)


# Registered *before* the /{notification_id} routes below — FastAPI
# matches routes in registration order, and /notifications/devices
# would otherwise be swallowed by /{notification_id} (with "devices"
# failing to parse as an int) if it came after.
@router.patch("/notifications/{notification_id}", response_model=NotificationResponse)
def mark_notification_read(
    notification_id: int,
    body: NotificationMarkReadRequest,
    service: NotificationService = Depends(get_notification_service),
) -> NotificationResponse:
    record = service.mark_read(notification_id, read=body.read)
    if record is None:
        raise HTTPException(
            status_code=404, detail=f"No notification found with id {notification_id}"
        )
    return _to_response(record)


@router.post("/notifications/read-all", status_code=204, response_model=None)
def mark_all_notifications_read(
    service: NotificationService = Depends(get_notification_service),
) -> None:
    service.mark_all_read()


@router.delete("/notifications/{notification_id}", status_code=204, response_model=None)
def delete_notification(
    notification_id: int,
    service: NotificationService = Depends(get_notification_service),
) -> None:
    if not service.delete_notification(notification_id):
        raise HTTPException(
            status_code=404, detail=f"No notification found with id {notification_id}"
        )


@router.delete("/notifications", status_code=204, response_model=None)
def clear_notifications(
    service: NotificationService = Depends(get_notification_service),
) -> None:
    service.clear_all()


@router.websocket("/ws/notifications")
async def notifications_ws(websocket: WebSocket) -> None:
    if not is_allowed_ws_origin(websocket.headers.get("origin"), get_settings().cors_origins_list):
        await websocket.close(code=1008)
        return

    broadcaster: NotificationBroadcaster = websocket.app.state.notification_broadcaster

    await websocket.accept()
    broadcaster.connect(websocket)
    try:
        # No inbound messages are expected — this call just blocks until
        # the client disconnects, same as /ws/conversation.
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        broadcaster.disconnect(websocket)
