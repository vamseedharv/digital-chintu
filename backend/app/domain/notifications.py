"""Domain-level notification delivery contract. `017_Reminders`/`018_Alarms`
were the first features that needed to notify a user of something
happening at a scheduled time; `029_Notifications` is the feature that
implements the real, user-facing delivery mechanism this module always
pointed at — an in-app notification center (toast + history), not just a
server log line. See docs/features/029_Notifications.md.

`NotificationSink` itself is unchanged in shape from the interface `017`
originally defined — `029` implements it for real
(app/core/notifications/notification_center_sink.py) rather than replacing
it, which is exactly why `017`/`018` need no business-logic changes of
their own, only a different concrete sink wired in app/main.py.
"""

from dataclasses import dataclass
from datetime import datetime
from typing import Protocol


@dataclass(frozen=True)
class Notification:
    """One notification to deliver. `source` is a free-text provenance tag
    (e.g. "reminder", "alarm") — same "arbitrary caller-chosen string,
    never interpreted by the app itself" shape as
    `ContextFactModel.source` — defaulted so every existing caller of this
    dataclass keeps working unchanged; `029`'s own reminder/alarm wiring
    is the first to set it explicitly, purely for a nicer notification-
    center display (an icon/label per category), not for any routing
    decision."""

    title: str
    body: str
    source: str = "system"


class NotificationSink(Protocol):
    """Delivers a notification somewhere. `029_Notifications` provides the
    real implementation (`app/core/notifications/notification_center_sink.py`
    — persists to history and pushes live to connected clients);
    `017_Reminders` shipped `LoggingNotificationSink`
    (app/core/notifications/logging_sink.py) as the original stand-in, kept
    around as a harmless fallback/test double rather than deleted.
    """

    async def notify(self, notification: Notification) -> None: ...


@dataclass(frozen=True)
class NotificationRecord:
    """A notification as persisted in the in-app notification center's
    history — the durable counterpart to the ephemeral `Notification`
    above. `read_at` is `None` until a user (or "mark all read") clears
    it — independent of `created_at`, same "system timestamp vs. user
    action" split `ReminderModel`'s `fired_at`/`completed` already
    established for itself."""

    id: int
    title: str
    body: str
    source: str
    created_at: datetime
    read_at: datetime | None

    @property
    def read(self) -> bool:
        return self.read_at is not None
