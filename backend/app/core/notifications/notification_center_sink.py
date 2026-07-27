"""The real `NotificationSink` implementation (029_Notifications),
replacing `017_Reminders`' `LoggingNotificationSink` stand-in: persists
every notification into the in-app notification center's durable history
and pushes it live to every connected `/ws/notifications` client.

Resolves a fresh DB session per `notify()` call via `get_db_session` —
same "resolve fresh, don't cache" precedent
app/core/reminders/runtime.py's `ReminderRuntime` already established for
itself (this sink is invoked from that same kind of scheduler-sweep
context, not a request), reusing app/main.py's own
`_make_db_session_factory` rather than inventing a second one.
"""

import logging
from collections.abc import Callable
from contextlib import AbstractContextManager
from typing import Protocol

from sqlalchemy.orm import Session

from app.domain.notifications import Notification, NotificationRecord
from app.repositories.notification_repository import NotificationRepository
from app.services.notification_service import DEFAULT_HISTORY_LIMIT, NotificationService

logger = logging.getLogger(__name__)


class Broadcaster(Protocol):
    """The subset of `app.core.notifications.broadcaster.NotificationBroadcaster`
    this sink actually needs — a structural type (not the concrete class)
    so a test's fake broadcaster satisfies it without inheriting from
    anything, the same reasoning `app.core.notifications.alarm_sink`'s
    `SpeechSynthesizer` Protocol already established for itself."""

    async def broadcast(self, record: NotificationRecord) -> None: ...


class NotificationCenterSink:
    """Implements `app.domain.notifications.NotificationSink`."""

    def __init__(
        self,
        *,
        get_db_session: Callable[[], AbstractContextManager[Session]],
        broadcaster: Broadcaster,
        history_limit: int = DEFAULT_HISTORY_LIMIT,
    ) -> None:
        self._get_db_session = get_db_session
        self._broadcaster = broadcaster
        self._history_limit = history_limit

    async def notify(self, notification: Notification) -> None:
        with self._get_db_session() as db:
            record = NotificationService(
                NotificationRepository(db), history_limit=self._history_limit
            ).record_notification(
                title=notification.title, body=notification.body, source=notification.source
            )
        await self._broadcaster.broadcast(record)
