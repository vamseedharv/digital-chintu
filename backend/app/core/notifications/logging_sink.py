"""The only `NotificationSink` implementation until `029_Notifications`
exists — logs at INFO level instead of actually surfacing a notification
anywhere a user would see it. A deliberate, honest stand-in: visible in
server logs (`backend/logs/`, see docs/architecture's logging setup), not
a real user-facing delivery mechanism. See
app/domain/notifications.py and docs/features/017_Reminders.md's
"Notification delivery (stub for 029)"."""

import logging

from app.domain.notifications import Notification

logger = logging.getLogger(__name__)


class LoggingNotificationSink:
    """Implements `app.domain.notifications.NotificationSink`."""

    async def notify(self, notification: Notification) -> None:
        logger.info("Notification: %s — %s", notification.title, notification.body)
