"""Domain-level notification delivery contract. `017_Reminders` is the
first feature that needs to notify a user of something happening at a
scheduled time; `029_Notifications` (unstarted) will provide the real,
user-facing delivery mechanism (dashboard toast, push, etc.) implementing
this same interface — defined here now so `017` has something concrete
to call without inventing `029`'s own scope. See
docs/features/017_Reminders.md's "Notification delivery (stub for 029)".
"""

from dataclasses import dataclass
from typing import Protocol


@dataclass(frozen=True)
class Notification:
    title: str
    body: str


class NotificationSink(Protocol):
    """Delivers a notification somewhere. `029_Notifications` will provide
    the real implementation (dashboard, push, etc.); `017_Reminders` ships
    `LoggingNotificationSink` (app/core/notifications/logging_sink.py) as
    a stand-in — visible in server logs, not a real user-facing surface.
    """

    async def notify(self, notification: Notification) -> None: ...
