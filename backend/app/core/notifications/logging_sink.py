"""`017_Reminders`' original `NotificationSink` stand-in — logs at INFO
level instead of actually surfacing a notification anywhere a user would
see it. Superseded as the production sink by `029_Notifications`'
`NotificationCenterSink` (app/core/notifications/notification_center_sink.py),
which app/main.py now wires into `ReminderRuntime`/`AlarmRuntime` instead
of this class. Kept around (not deleted) as a minimal, DB-free
`NotificationSink` double — still useful wherever a test needs *a* sink
without exercising the real one's persistence/broadcast side effects. See
app/domain/notifications.py."""

import logging

from app.domain.notifications import Notification

logger = logging.getLogger(__name__)


class LoggingNotificationSink:
    """Implements `app.domain.notifications.NotificationSink`."""

    async def notify(self, notification: Notification) -> None:
        logger.info("Notification: %s — %s", notification.title, notification.body)
