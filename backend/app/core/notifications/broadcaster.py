"""Fans out newly recorded notifications to every currently-connected
`/ws/notifications` client — the real-time "toast" half of
029_Notifications' delivery mechanism, the history/REST half being
app/services/notification_service.py. Connection management is
`052_Cloud_Voice_Endpoints`' shared `ConnectionRegistry`
(`app/core/ws_registry.py`, extracted in `052c` from what used to be this
module's own byte-for-byte-duplicated copy of
`app/core/voice/conversation.py`'s `ConversationRuntime` connection-fan-out).
No event-bus subscription of its own: there's no upstream bus to listen to
here — `app/core/notifications/notification_center_sink.py` calls
`broadcast()` directly, right after persisting a record.

Unlike before `052c`, this class now *does* have a `start()`/`stop()`
lifecycle — not for any event-bus subscription, but solely to own the
registry's heartbeat background task (see `ws_registry.py`'s own docstring
for why the heartbeat exists), wired into `main.py`'s `lifespan()` the same
way `ConversationRuntime`'s already was.
"""

import logging
from dataclasses import dataclass

from app.core.ws_registry import ConnectionLike, ConnectionRegistry
from app.domain.notifications import NotificationRecord

logger = logging.getLogger(__name__)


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
    def __init__(self, *, heartbeat_interval_seconds: float | None = 30.0) -> None:
        self._registry: ConnectionRegistry[ConnectionLike] = ConnectionRegistry(
            name="Notification", heartbeat_interval_seconds=heartbeat_interval_seconds
        )
        self._started = False

    @property
    def _connections(self) -> frozenset[ConnectionLike]:
        # Kept for tests that peek at internal state directly (predates the
        # 052c registry extraction) — delegates to the registry rather than
        # duplicating its storage.
        return self._registry.connections

    async def start(self) -> None:
        if self._started:
            return
        self._registry.start_heartbeat()
        self._started = True

    async def stop(self) -> None:
        if self._started:
            await self._registry.stop_heartbeat()
            self._started = False
        self._registry.clear()

    def connect(self, connection: ConnectionLike) -> None:
        self._registry.connect(connection)

    def disconnect(self, connection: ConnectionLike) -> None:
        self._registry.disconnect(connection)

    async def broadcast(self, record: NotificationRecord) -> None:
        data = NotificationPushMessage(record).to_dict()
        await self._registry.broadcast(data)
