"""SQLAlchemy ORM models. Persistence-technology-specific — pure domain
concepts live in app/domain instead (see docs/architecture/03_DATABASE_DESIGN.md).
"""

from datetime import UTC, datetime, time

from sqlalchemy import Boolean, DateTime, Integer, String, Text, Time
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class SettingModel(Base):
    """A single overridden setting. `key` matches a `SettingKey`
    (app/domain/settings.py); `value` is plain text — the repository/service
    layer is responsible for serializing and parsing it. Generic key/value
    shape on purpose: a new setting is a new key, never a schema migration.
    """

    __tablename__ = "settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class ReminderModel(Base):
    """A single reminder (017_Reminders) — the third real table, and the
    first with a surrogate integer primary key rather than a natural
    string one (`settings`/`context_facts` are both keyed by an arbitrary
    caller-chosen string; a reminder has no natural unique key of its
    own). `completed` (user marked done) and `fired_at` (system already
    notified) are independent — see app/domain/reminders.py's own
    docstring. No index beyond the primary key, same "small table, a
    full scan is fine at this scale" reasoning `settings`/`context_facts`
    already established (see docs/architecture/03_DATABASE_DESIGN.md) —
    a household's reminder count is expected to stay small.
    """

    __tablename__ = "reminders"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    remind_at: Mapped[datetime] = mapped_column(DateTime, nullable=False)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    # Set by the scheduler's due-check sweep once a notification has been
    # sent for this reminder — None means "not fired yet". Independent of
    # `completed` (see class docstring).
    fired_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class AlarmModel(Base):
    """A single recurring alarm (018_Alarms) — the fourth real table.
    `time_of_day` and `days_of_week` describe a recurring wall-clock
    schedule rather than a single point in time (unlike `ReminderModel`
    .remind_at) — see app/domain/alarms.py's own module docstring for why
    this is deliberately server/device local time, not UTC.
    `days_of_week` is a small (at most 7 values), fixed-cardinality set,
    stored as a comma-separated string of `Weekday` values (e.g.
    "monday,wednesday,friday") rather than a child table — the repository
    layer serializes/parses it, same "generic small column, not a schema
    migration" reasoning `SettingModel.value` established. `last_fired_at`
    tracks only the date an occurrence last fired (see
    app/domain/alarms.py's `is_alarm_due`), distinct from `enabled` (a
    whole-alarm on/off toggle). No index beyond the primary key, same
    "small table" reasoning as every other table here.
    """

    __tablename__ = "alarms"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    label: Mapped[str] = mapped_column(String(200), nullable=False)
    time_of_day: Mapped[time] = mapped_column(Time, nullable=False)
    days_of_week: Mapped[str] = mapped_column(String(64), nullable=False)
    enabled: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    last_fired_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class TodoModel(Base):
    """A single to-do item (019_Todo) — the fifth real table, reusing
    `reminders`'/`alarms`' surrogate integer primary key convention.
    `due_at` is nullable and, unlike `ReminderModel.remind_at`, is never
    read by a scheduler — it exists for the user's own sorting/overdue
    display only (see app/domain/todos.py's own docstring and
    docs/features/019_Todo.md's "Precondition check" for why this feature
    deliberately does not register a scheduler job or depend on
    NotificationSink). No index beyond the primary key, same "small
    table, full scan is fine at this scale" reasoning every other table
    here already established.
    """

    __tablename__ = "todos"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class ShoppingItemModel(Base):
    """A single shopping list item (020_Shopping_List) — the sixth real
    table, reusing `reminders`'/`alarms`'/`todos`' surrogate integer
    primary key convention. Deliberately its own table, not a shared
    "list item" model with `TodoModel` — see
    app/domain/shopping.py's own docstring and
    docs/features/020_Shopping_List.md's "Precondition check" for why.
    `quantity` is a short free-text field ("2 gallons", "1 dozen"), not a
    structured amount+unit. No index beyond the primary key, same "small
    table" reasoning every other table here already established.
    """

    __tablename__ = "shopping_items"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    quantity: Mapped[str | None] = mapped_column(String(50), nullable=True)
    completed: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class NoteModel(Base):
    """A single free-text note (021_Notes) — the seventh real table,
    reusing `reminders`'/`alarms`'/`todos`'/`shopping_items`' surrogate
    integer primary key convention. `title` is nullable (a quick note
    doesn't need one); `body` is the one required field. No dedicated
    search-index column — `note_repository.py`'s `get_all(query=...)`
    filters directly against `title`/`body` via SQL `LIKE`, so in-app
    search needed no schema change (see
    docs/features/021_Notes.md's "Precondition check"). No index beyond
    the primary key, same "small table, full scan is fine at this scale"
    reasoning every other table here already established.
    """

    __tablename__ = "notes"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str | None] = mapped_column(String(200), nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class SecretModel(Base):
    """A single encrypted secret (groundwork for Phase 5 integrations —
    see docs/architecture/06_SECURITY.md's "Secrets management" section).
    `name` is an arbitrary, caller-chosen string, the same "no fixed
    enum" shape as `ContextFactModel.key` — any future feature can store
    a new secret under a new name without a schema change. `ciphertext`
    is a Fernet token (itself URL-safe base64 text, see
    app/core/secrets/fernet_encryptor.py) — this table never holds a
    plaintext value; only app/services/secrets_service.py, given the
    env-only `SECRET_ENCRYPTION_KEY`, can turn a row back into one.
    """

    __tablename__ = "secrets"

    name: Mapped[str] = mapped_column(String(128), primary_key=True)
    ciphertext: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class NotificationModel(Base):
    """A single delivered notification (029_Notifications) — the ninth
    real table, reusing the surrogate integer primary key convention
    `reminders`/`alarms`/`todos`/`shopping_items`/`notes` already
    established. `source` is a free-text provenance tag (e.g. "reminder",
    "alarm", "system"), same "arbitrary string, never interpreted by the
    app itself" shape as `ContextFactModel.source`. `read_at` is nullable
    — `None` means unread; independent of `created_at`, the same "system
    timestamp vs. user action" split `ReminderModel`'s `fired_at`/
    `completed` already established. No `updated_at` — a notification
    record is never edited after creation, only marked read or deleted,
    unlike every other table above. History is bounded by
    `NOTIFICATION_HISTORY_LIMIT` (see app/services/notification_service.py)
    rather than an index — same "small table, prune instead of paginate"
    reasoning that keeps every table in this app fast without extra
    indexing.
    """

    __tablename__ = "notifications"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    source: Mapped[str] = mapped_column(String(64), nullable=False, default="system")
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    read_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)


class ContextFactModel(Base):
    """A single durable, named fact (033_Context_Memory) — user preferences
    learned over time or recurring patterns, meant to survive a restart
    and be shared across conversations. Generic key/value shape, same
    reasoning as `SettingModel` above: a new fact is a new row, never a
    schema migration — but `key` is an arbitrary caller-chosen string, not
    a fixed enum like `SettingKey` (see app/domain/context_memory.py).
    """

    __tablename__ = "context_facts"

    key: Mapped[str] = mapped_column(String(128), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    # Optional provenance tag (e.g. "intent:favorite_team") — who recorded
    # this fact, for auditing; never interpreted by the app itself.
    source: Mapped[str | None] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class PushDeviceModel(Base):
    """A registered mobile push-notification device (038_Mobile_API) —
    the tenth real table. `push_token` is the primary key, same natural-
    key shape `ContextFactModel.key`/`SettingModel.key` already
    established — re-registering the same token upserts rather than
    duplicating. Registry only: nothing in this app reads this table to
    actually send a push yet (see app/domain/push_devices.py's own
    docstring) — a future push-delivery feature is what would query it.
    """

    __tablename__ = "push_devices"

    push_token: Mapped[str] = mapped_column(String(500), primary_key=True)
    platform: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )


class UserModel(Base):
    """A single household member's profile (037_User_Profiles) — the
    eleventh real table, and the first to hold a real credential of its
    own (`password_hash`, never plaintext — see
    app/core/security/password_hashing.py). `username` is a natural,
    caller-chosen unique key (case-sensitive), enforced by a unique
    constraint rather than being the primary key itself — a surrogate
    integer `id` is what every other table (`ReminderModel` onward)
    references a row by, and username needs to stay renamable in a
    future feature without that being a primary-key change. No foreign
    key from `UserSettingModel.user_id` to this table's `id` — same "no
    foreign keys yet" convention every other table in this app already
    accepts (see docs/architecture/03_DATABASE_DESIGN.md's own "Not
    implemented yet"); `UserService.delete_user()` cleans up a deleted
    user's `user_settings` rows itself, at the application layer.
    """

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    display_name: Mapped[str] = mapped_column(String(100), nullable=False)
    avatar_color: Mapped[str] = mapped_column(String(16), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, default=lambda: datetime.now(UTC)
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )


class UserSettingModel(Base):
    """A single overridden setting for one household member
    (037_User_Profiles) — the twelfth real table, and the second
    composite-primary-key table after `UserSettingModel`'s own sibling
    concept, `SettingModel` (which this mirrors field-for-field, scoped
    by `user_id`). `key` matches a `UserSettingKey`
    (app/domain/user_settings.py) — a small, fixed set (theme, TTS
    voice, language), not every `SettingKey`; see that module's own
    docstring for why only those three are personally overridable.
    """

    __tablename__ = "user_settings"

    user_id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime,
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )
