"""Business logic for the in-app notification center (029_Notifications):
records deliveries into durable history and bounds that history's growth.
See docs/features/029_Notifications.md.

Deliberately does *not* implement `app.domain.notifications.NotificationSink`
itself — that Protocol's `notify()` returns `None`, but callers of
`record_notification()` below (the WebSocket-pushing sink,
app/core/notifications/notification_center_sink.py) need the created
`NotificationRecord` back to broadcast it. Keeping this service's own
method names distinct from the Protocol avoids that return-type mismatch
entirely, rather than working around it.
"""

from datetime import UTC, datetime

from app.domain.notifications import NotificationRecord
from app.repositories.notification_repository import NotificationRepository

DEFAULT_HISTORY_LIMIT = 200


class NotificationService:
    def __init__(
        self,
        repository: NotificationRepository,
        *,
        history_limit: int = DEFAULT_HISTORY_LIMIT,
    ) -> None:
        self._repository = repository
        self._history_limit = history_limit

    def record_notification(self, *, title: str, body: str, source: str) -> NotificationRecord:
        """Persists a new notification, then prunes anything beyond the
        configured history limit — pruning happens on every write rather
        than on read, so `list_notifications()`/`get_unread_count()` never
        need to reason about a cap themselves."""
        record = self._repository.create(title=title, body=body, source=source)
        self._repository.prune(keep=self._history_limit)
        return record

    def list_notifications(self) -> list[NotificationRecord]:
        return self._repository.get_all()

    def get_unread_count(self) -> int:
        return self._repository.count_unread()

    def mark_read(self, notification_id: int, *, read: bool = True) -> NotificationRecord | None:
        read_at = datetime.now(UTC) if read else None
        return self._repository.mark_read(notification_id, read_at=read_at)

    def mark_all_read(self) -> int:
        return self._repository.mark_all_read(read_at=datetime.now(UTC))

    def delete_notification(self, notification_id: int) -> bool:
        return self._repository.delete(notification_id)

    def clear_all(self) -> None:
        self._repository.delete_all()
