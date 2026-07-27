"""Fans out newly recorded notifications to every currently-connected
`/ws/notifications` client — the real-time "toast" half of
029_Notifications' delivery mechanism, the history/REST half being
app/services/notification_service.py. Structurally identical to
app/core/voice/conversation.py's `ConversationRuntime` connection-fan-out
(one `ConnectionLike` Protocol, a `set` of connections, a failing
`send_json` drops just that connection), but with no event-bus
subscription of its own: there's no upstream bus to listen to here —
`app/core/notifications/notification_center_sink.py` calls `broadcast()`
directly, right after persisting a record, so this class needs no
`start()`/`stop()` lifecycle either.
"""

import logging
from dataclasses import dataclass
from typing import Protocol

from app.domain.notifications import NotificationRecord

logger = logging.getLogger(__name__)


class ConnectionLike(Protocol):
    """The one method this module needs from a WebSocket connection.
    `starlette.websockets.WebSocket` satisfies this structurally — same
    minimal-Protocol reasoning as conversation.py's own `ConnectionLike`,
    defined separately here rather than imported/shared since
    notifications has no other dependency on the voice package."""

    async def send_json(self, data: dict[str, object]) -> None: ...


@dataclass(frozen=True)
class NotificationPushMessage:
    record: NotificationRecord

    def to_dict(self) -> dict[str, object]:
        record = self.record
        return {
            "type": "notification",
            "id": record.id,
            "title": record.title,
            "body": record.body,
            "source": record.source,
            "created_at": record.created_at.isoformat(),
            "read_at": record.read_at.isoformat() if record.read_at is not None else None,
        }


class NotificationBroadcaster:
    def __init__(self) -> None:
        self._connections: set[ConnectionLike] = set()

    def connect(self, connection: ConnectionLike) -> None:
        self._connections.add(connection)

    def disconnect(self, connection: ConnectionLike) -> None:
        self._connections.discard(connection)

    async def broadcast(self, record: NotificationRecord) -> None:
        data = NotificationPushMessage(record).to_dict()
        for connection in list(self._connections):
            try:
                await connection.send_json(data)
            except Exception:
                logger.exception("Notification WebSocket send failed; dropping connection")
                self._connections.discard(connection)
