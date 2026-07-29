"""Domain-level concepts for registering a mobile device's push token
(038_Mobile_API) — framework-independent, no SQLAlchemy/Pydantic
coupling. This is a registry only: no code in this app actually sends a
push notification yet (no FCM/APNs integration exists). It exists so a
future push-delivery feature has somewhere to look up tokens, the same
"define the interface, ship an honest stub" discipline `017_Reminders`
used for `LoggingNotificationSink` — see
`app/domain/notifications.py`'s own `NotificationSink` Protocol, which
a future `PushNotificationSink` would implement, querying this registry
for who to notify.
"""

from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class PushPlatform(StrEnum):
    """Which push service a token belongs to — string-valued (not
    IntEnum) so it serializes directly as a friendly REST API value,
    same reasoning `app/domain/alarms.py`'s `Weekday` already
    established for itself."""

    IOS = "ios"
    ANDROID = "android"


@dataclass(frozen=True)
class PushDevice:
    """One registered device. `push_token` is the natural primary key
    (a token is already unique per device+app-install by construction,
    the same "arbitrary caller-chosen string as the key" shape
    `SettingModel`/`ContextFactModel` already use) — re-registering the
    same token (e.g. the OS rotated it, or the app re-registers on every
    launch) is an upsert, never a duplicate row."""

    push_token: str
    platform: PushPlatform
    created_at: datetime
