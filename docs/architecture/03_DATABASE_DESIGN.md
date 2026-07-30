# 03 Database Design

Status: **Implemented** — SQLite via SQLAlchemy, migrated with Alembic. The
`settings` table (`008_Settings`) is the first real schema; see
[docs/features/008_Settings.md](../features/008_Settings.md) for the
feature this backs. `context_facts` (`033_Context_Memory`) is the second —
see [docs/features/033_Context_Memory.md](../features/033_Context_Memory.md).
`reminders` (`017_Reminders`) is the third — see
[docs/features/017_Reminders.md](../features/017_Reminders.md).
`alarms` (`018_Alarms`) is the fourth — see
[docs/features/018_Alarms.md](../features/018_Alarms.md). `todos`
(`019_Todo`) is the fifth — see
[docs/features/019_Todo.md](../features/019_Todo.md). `shopping_items`
(`020_Shopping_List`) is the sixth — see
[docs/features/020_Shopping_List.md](../features/020_Shopping_List.md).
`notes` (`021_Notes`) is the seventh — see
[docs/features/021_Notes.md](../features/021_Notes.md). `secrets`
(groundwork resolved by `023_Weather`) is the eighth — see
[docs/architecture/06_SECURITY.md](06_SECURITY.md)'s "Secrets management"
section and [docs/features/023_Weather.md](../features/023_Weather.md).
`notifications` (`029_Notifications`) is the ninth — see
[docs/features/029_Notifications.md](../features/029_Notifications.md).

## Why the first model is `settings`, not a Phase 4 feature

Earlier planning ([BACKLOG.md](../../BACKLOG.md),
[ROADMAP.md](../../ROADMAP.md)) expected `017_Reminders`/`018_Alarms`
(Phase 4) to introduce the first database model and Alembic together, on
the theory that nothing before Phase 4 genuinely needed persistence. That
held until Settings (008): a Settings feature that can't durably save a
change isn't a Settings feature — env vars can't be safely rewritten from a
running app, and a per-browser `localStorage` override (the pattern
`ThemeProvider` already used for the theme *toggle*) isn't sufficient for
settings that need to be the same across every client (Smart Display, web,
Android — see [docs/Foundation/01_Project_Vision.md](../Foundation/01_Project_Vision.md)).

This was flagged and decided explicitly, not assumed: Settings became the
first real DB model and introduced Alembic ahead of Phase 4. Phase 4 now
reuses this same Alembic setup rather than introducing it fresh — see
[BACKLOG.md](../../BACKLOG.md)'s "Resolved ahead of schedule".

## Why the second table is `context_facts`, also not a Phase 4 feature

The same reasoning repeated once more, in the same direction: Phase 4 was
also expected to add "the first *new* model on top of that same Alembic
setup" (see [ROADMAP.md](../../ROADMAP.md)'s Phase 4 entry, as it read
before `033_Context_Memory`). `033_Context_Memory` (Phase 3) needed that
second table instead — durable, cross-session "user preferences learned
over time and recurring patterns" is, by definition, data that must
survive a restart, unlike `016_Session_Memory`'s deliberately in-memory
short-term store (see that feature's own "Persistence decision"). This was
flagged and decided explicitly in
[033_Context_Memory.md](../features/033_Context_Memory.md)'s own
"Precondition check" section, and [BACKLOG.md](../../BACKLOG.md)'s
"Resolved ahead of schedule" gained a second entry for it, mirroring
`008`'s own precedent.

## `reminders` is genuinely the first Phase 4 table

Unlike the two entries above, this one holds: `017_Reminders` (Phase 4)
introduces the third table on top of the same Alembic setup `008`/`033`
already proved out — no new migration tooling, no new "should this be
ahead of schedule" question to answer, since Phase 4 was always where
the *scheduler's* first real job was expected to land regardless of
which table arrived when (see
[BACKLOG.md](../../BACKLOG.md)'s "Before Phase 4" item). `reminders` is
also the first table with a surrogate integer primary key rather than a
natural string one — see its own schema entry below.

## Engine and connection

SQLite, via SQLAlchemy 2.0's `Mapped`/`mapped_column` declarative style
(`backend/app/db/base.py`'s `Base`, `backend/app/db/session.py`'s
`engine`/`SessionLocal`/`get_db()` — unchanged infrastructure from
`001_Project_Setup`). `check_same_thread=False` is required because FastAPI
serves each request on a worker thread that didn't create the engine.
`DATABASE_URL` (env var, `backend/app/core/config.py`) is the single source
of truth for the connection string — Alembic reads the same value (see
"Migrations" below) rather than duplicating it.

## Schema

### `settings`

A generic key/value table — deliberately schema-less per individual
setting, so adding a new one is a new row, never a new column or a new
migration:

| Column | Type | Notes |
|---|---|---|
| `key` | `VARCHAR(64)`, primary key | Matches a `SettingKey` (`backend/app/domain/settings.py`) — today `app_name`, `default_theme`. |
| `value` | `TEXT`, not null | Plain text; the repository/service layer serializes and parses it (e.g. a `Theme` enum's `.value`). |
| `updated_at` | `DATETIME`, not null | Set on insert and update. |

A row's *absence* is meaningful: no row for a key means "use the env-driven
default" (`app.core.config.Settings`), resolved by
`app/services/settings_service.py`'s `SettingsService.get_effective_settings()`.
This is why the table has no row for every possible setting up front — only
overridden ones are ever written.

No indexes beyond the primary key — the table is small (one row per
managed setting) and every read is either a point lookup by `key` or a
full scan (`get_all()`), both fine unindexed at this scale.

### `context_facts`

Also a generic key/value table (`033_Context_Memory`) — but unlike
`settings`, `key` is an arbitrary, caller-chosen string, not a fixed enum
(`SettingKey`). Any feature can record a new *kind* of fact under a new
key without a code change here, only a new key it decides to use:

| Column | Type | Notes |
|---|---|---|
| `key` | `VARCHAR(128)`, primary key | Arbitrary, caller-chosen — e.g. `favorite_team`, `preferred_wake_time`. Not validated against any fixed set. |
| `value` | `TEXT`, not null | Plain text, bounded to 1000 characters by `app/services/context_memory_service.py` — a data-minimization bound, not a schema constraint (see [06_SECURITY.md](06_SECURITY.md)). |
| `source` | `VARCHAR(64)`, nullable | Optional free-text provenance tag (e.g. `"intent:favorite_team"`) — which subsystem recorded this fact, for auditing; never interpreted by the app itself. |
| `created_at` | `DATETIME`, not null | Set on insert; preserved across later updates to the same key. |
| `updated_at` | `DATETIME`, not null | Set on insert and on every update. |

No foreign key to `settings` — the two tables are unrelated; nothing has
needed to join them. No indexes beyond the primary key, same reasoning as
`settings` — small table, point lookups or a full scan.

### `reminders`

The first table with a surrogate integer primary key (`017_Reminders`) —
`settings`/`context_facts` are both keyed by a natural string; a
reminder has no natural unique key of its own:

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key. |
| `title` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `description` | `TEXT`, nullable | Optional; an empty string is a real "no description" value, distinct from `NULL` (not provided in a partial update). |
| `remind_at` | `DATETIME`, not null | Always stored as UTC — see `docs/features/017_Reminders.md`'s "Timezone handling" for why every accepted value must be timezone-aware, and for the SQLite naive-round-trip wrinkle this column has in common with every other `DATETIME` column in this app. |
| `completed` | `BOOLEAN`, not null, default `false` | A user action, independent of `fired_at`. |
| `fired_at` | `DATETIME`, nullable | A system action — set by the scheduler's due-check sweep (`app/core/reminders/runtime.py`); `NULL` means not yet fired. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, same pattern as `settings`/`context_facts`. |

No foreign key to `settings`/`context_facts` — all three tables remain
independent; nothing has needed to join them. No indexes beyond the
primary key: `get_due()`'s `WHERE remind_at <= now AND fired_at IS NULL
AND completed = false` query is a full scan today, the same "small
table at this household scale" reasoning as the other two tables — worth
revisiting only if a real deployment's reminder count ever makes that
scan measurably slow, not speculatively now.

### `alarms`

The fourth table (`018_Alarms`), reusing `reminders`' surrogate integer
primary key convention. Unlike `reminders.remind_at` (a UTC-normalized
absolute instant), `time_of_day`/`last_fired_at` here are deliberately
**never** tzinfo-aware — see `docs/features/018_Alarms.md`'s "Design
decision — server/device local wall-clock time, not UTC" for the full
reasoning (an alarm is a recurring wall-clock schedule, evaluated
against the server/device's own local clock, not a UTC instant):

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as `reminders`. |
| `label` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `time_of_day` | `TIME`, not null | Bare wall-clock time, no timezone offset — server/device local. |
| `days_of_week` | `VARCHAR(64)`, not null | Comma-separated `Weekday` values (e.g. `"monday,wednesday,friday"`), parsed/serialized by the repository — a small, fixed-cardinality (≤7) set, same "generic column, not a schema migration" reasoning `settings.value` established, not a child table. Always non-empty (service-validated). |
| `enabled` | `BOOLEAN`, not null, default `true` | Whole-alarm on/off toggle, independent of `days_of_week` and `last_fired_at`. |
| `last_fired_at` | `DATETIME`, nullable | Tracks only the *date* an occurrence last fired (`app/domain/alarms.py`'s `is_alarm_due`); deliberately never tzinfo-aware, unlike `reminders.fired_at`. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, UTC — same pattern as every other table. |

No foreign key to any other table. No indexes beyond the primary key —
`pop_due_alarms()` fetches every alarm and evaluates `is_alarm_due()` in
Python rather than a SQL `WHERE` (a comma-separated `days_of_week`
column plus a grace-window comparison isn't expressible as one query),
the same "full scan is fine at this household scale" reasoning as every
other table here.

### `todos`

The fifth table (`019_Todo`), reusing `reminders`'/`alarms`' surrogate
integer primary key convention. Unlike `reminders.remind_at`, `due_at`
here is **not** read by any scheduler — it exists only for the user's
own sorting/overdue display; see `docs/features/019_Todo.md`'s
"Precondition check" for the explicit decision not to attach
notifications to a to-do's due date:

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as `reminders`/`alarms`. |
| `title` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `description` | `TEXT`, nullable | Optional; `NULL` means "not provided". |
| `due_at` | `DATETIME`, nullable | Optional; when present, always stored as UTC (service-validated, same rule as `reminders.remind_at`) — read only by API responses and the Dashboard widget, never by a background job. `NULL` means "no due date", a real, distinct, clearable state — `app/repositories/todo_repository.py`'s `update()` takes a `due_at_provided` flag to distinguish "clear it" from "leave it unchanged". |
| `completed` | `BOOLEAN`, not null, default `false` | User action. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, UTC — same pattern as every other table. |

No foreign key to any other table. No indexes beyond the primary key,
same "small table" reasoning as every other table here. `get_all()`
orders by `due_at` with undated items last (`ORDER BY due_at IS NULL,
due_at`), a full scan at this table's expected size.

### `shopping_items`

The sixth table (`020_Shopping_List`), reusing `reminders`'/`alarms`'/
`todos`' surrogate integer primary key convention. Deliberately its own
table, not a shared "list item" model with `todos` — see
`docs/features/020_Shopping_List.md`'s "Precondition check" for the full
reasoning (the two items' natural shapes differ enough — quantity vs.
due date — that a shared schema would mean dead-weight columns on every
row):

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as `reminders`/`alarms`/`todos`. |
| `name` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `quantity` | `VARCHAR(50)`, nullable | Optional free text (e.g. `"2 gallons"`); a blank value is normalized to `NULL`, not stored as `""` (unlike `todos.description`, which keeps a blank string as a real, distinct value — see `020`'s own service docstring for why quantity's semantics differ). `shopping_item_repository.py`'s `update()` takes a `quantity_provided` flag, the same clearable-optional-field pattern `todos.due_at_provided` established. |
| `completed` | `BOOLEAN`, not null, default `false` | "Checked off" / bought. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, UTC — same pattern as every other table. |

No foreign key to any other table. No indexes beyond the primary key,
same "small table" reasoning as every other table here. `get_all()`
orders by `completed` then `id` (`ORDER BY completed, id`) — unchecked
items first, each group in insertion order — a shopping-specific
ordering choice distinct from `todos`' `due_at` ordering, since a
shopping item has no due date.

### `notes`

The seventh table (`021_Notes`), reusing `reminders`'/`alarms`'/`todos`'/
`shopping_items`' surrogate integer primary key convention:

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as `reminders`/`alarms`/`todos`/`shopping_items`. |
| `title` | `VARCHAR(200)`, nullable | Optional; `NULL` means "untitled", a real, distinct, clearable state — `note_repository.py`'s `update()` takes a `title_provided` flag, the same clearable-optional-field pattern `todos.due_at_provided`/`shopping_items.quantity_provided` established. |
| `body` | `TEXT`, not null | The one required field, ≤10,000 chars (service-validated) — a note with no content isn't a note. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, UTC — same pattern as every other table. |

No foreign key to any other table. No dedicated search-index column —
in-app search (`GET /api/v1/notes?q=...`, see
`docs/features/021_Notes.md`'s "Precondition check") filters directly
against `title`/`body` via SQL `LIKE`, a full scan at this table's
expected size, the same "no premature indexing" reasoning every other
table here already establishes. No indexes beyond the primary key.
`get_all()` orders by `updated_at` descending (most-recently-edited
first) — a notes-specific ordering, distinct from every other table
here, since a note has neither a due date nor a checked state to sort
by.

### `secrets`

The eighth table — groundwork for Phase 5 integrations needing API
keys/OAuth tokens, resolved by `023_Weather` (see
[06_SECURITY.md](06_SECURITY.md)'s "Secrets management" section for the
full design rationale). Generic key/value shape like `settings`/
`context_facts` (`name` is an arbitrary, caller-chosen string, not a
fixed enum), but with one deliberate difference from every other table
here: the value column never holds plaintext.

| Column | Type | Notes |
|---|---|---|
| `name` | `VARCHAR(128)`, primary key | Arbitrary, caller-chosen — e.g. `weather_api_key`. Not validated against any fixed set, same shape as `context_facts.key`. |
| `ciphertext` | `TEXT`, not null | A Fernet token (`app/core/secrets/fernet_encryptor.py`) — itself URL-safe base64 text. Only decryptable given the env-only `SECRET_ENCRYPTION_KEY`; this table alone is never enough to recover a secret. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, UTC — same pattern as every other table. |

No foreign key to any other table. No indexes beyond the primary key,
same "small table" reasoning as every other table here — the number of
distinct secrets a self-hosted household deployment needs is expected to
stay in the single digits (one per configured integration).

### `notifications`

The ninth table (`029_Notifications`), reusing `reminders`'/`alarms`'/
`todos`'/`shopping_items`'/`notes`' surrogate integer primary key
convention. The real, persisted in-app notification center history
`017_Reminders`/`018_Alarms` originally stubbed a delivery interface for
(`NotificationSink`, `app/domain/notifications.py`) — see
`docs/features/029_Notifications.md`'s "Precondition check":

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as every table since `reminders`. |
| `title` | `VARCHAR(200)`, not null | Carried over as-is from whatever `Notification` a backend feature delivered — not independently re-validated (the delivering feature already validated its own title/label). |
| `body` | `TEXT`, not null | May be an empty string (e.g. a reminder with no description) — a real, meaningful value, not `NULL`. |
| `source` | `VARCHAR(64)`, not null, default `"system"` | Free-text provenance tag (e.g. `"reminder"`, `"alarm"`) — same "arbitrary string, never interpreted by the app itself" shape as `context_facts.source`. |
| `created_at` | `DATETIME`, not null | Set on insert — UTC, same pattern as every other table. |
| `read_at` | `DATETIME`, nullable | `NULL` means unread; set when a user marks it read (or via "mark all read") — independent of `created_at`, the same "system timestamp vs. user action" split `reminders.fired_at`/`completed` already established. |

No `updated_at` — a notification record is created once and only ever
marked read or deleted, never edited, unlike every table above. No
foreign key to any other table. No indexes beyond the primary key: unlike
every table above (all "small by household scale" alone), notification
history has no such natural cap — it's bounded directly instead, by
pruning the oldest rows beyond `NOTIFICATION_HISTORY_LIMIT` (default 200)
on every write (`app/services/notification_service.py`'s
`record_notification()`), so `get_all()`'s full-table scan stays cheap
regardless of how long the app has been running.

### `users`

The eleventh table (`037_User_Profiles`) — real household member
accounts, the table this document's own "Not implemented yet" section
had been pointing to since `008_Settings`:

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as every table since `reminders`. |
| `username` | `VARCHAR(64)`, unique, not null | A natural, caller-chosen unique key — kept as a unique *constraint*, not the primary key itself, so a future rename doesn't require changing every referencing row. Case-sensitive (SQLite's default `TEXT` collation). |
| `password_hash` | `VARCHAR(255)`, not null | Never plaintext — `pbkdf2_sha256$<iterations>$<salt_hex>$<hash_hex>`, see `docs/architecture/06_SECURITY.md`'s "Household user authentication". |
| `display_name` | `VARCHAR(100)`, not null | Shown in the profile switcher and Settings. |
| `avatar_color` | `VARCHAR(16)`, not null | A hex color from a small fixed UI palette — not a file upload. |
| `created_at` | `DATETIME`, not null | UTC, same pattern as every other table. |
| `updated_at` | `DATETIME`, not null | Same "set on insert, refreshed on update" pattern as `reminders`/`alarms`/etc. |

### `user_settings`

The twelfth table (`037_User_Profiles`) — per-profile settings
overrides, mirroring `settings`' own generic key/value shape but scoped
by `user_id`:

| Column | Type | Notes |
|---|---|---|
| `user_id` | `INTEGER`, part of composite primary key | No foreign key to `users.id` — same "no foreign keys yet" convention below; `UserService.delete_user()` cleans up a deleted user's rows here at the application layer. |
| `key` | `VARCHAR(64)`, part of composite primary key | Matches a `UserSettingKey` (`app/domain/user_settings.py`) — a small, fixed set (`theme`, `tts_voice`, `default_language`), not every `SettingKey`. |
| `value` | `TEXT`, not null | Same "generic text, service layer parses it" shape as `settings.value`. |
| `updated_at` | `DATETIME`, not null | Same pattern as `settings.updated_at`. |

A row's *absence* means "no override, use the household default" — the
same convention `settings`' own missing-row-means-unset already
established, applied per-user here.

## Migrations

[Alembic](https://alembic.sqlalchemy.org/), `backend/alembic/` +
`backend/alembic.ini`. `alembic/env.py` sets `sqlalchemy.url` from
`app.core.config.get_settings().database_url` at runtime — `alembic.ini`'s
own `sqlalchemy.url` is a placeholder, never actually read, so the
connection string is never duplicated between the app and its migrations.

**Migrations run as a separate step before the app starts, not from inside
FastAPI's lifespan.** `backend-dev`'s Makefile target and the Docker image's
`CMD` both do `alembic upgrade head && <start the app>`. This was a
deliberate choice over auto-migrating inside `lifespan()`: doing it there
would tie migration timing to whether `TestClient` happens to trigger the
ASGI lifespan for a given test (it doesn't, for a bare `TestClient(app)`),
risking either tests silently skipping migrations or — worse — tests
running real migrations against the developer's actual `DATABASE_URL` file.
Running `alembic upgrade head` as its own step sidesteps that entirely:
tests never invoke Alembic at all (see "Testing" below), and production
startup order is simple and explicit.

`0001_create_settings_table.py` through `0007_create_notes_table.py`,
plus `0008_create_secrets_table.py` and `0009_create_notifications_table.py`,
are the nine revisions today, a straight-line chain (each revises the one
before it). All directions are tested (`backend/tests/unit/test_migrations.py`,
via the real `alembic` CLI against a throwaway SQLite file) — `upgrade
head` creates all nine tables with the expected columns, `downgrade base`
removes them, `downgrade 0001` through `downgrade 0008` each remove only
the table(s) above that revision while leaving the rest intact (proving
each migration is independently reversible, not just collectively), and
`upgrade head` twice in a row is a safe no-op.

## Testing

Everything *except* `test_migrations.py` bypasses Alembic entirely:
`backend/tests/conftest.py`'s `make_test_client()`/`db_session` fixtures
create an isolated in-memory SQLite database per test via
`Base.metadata.create_all()` (fast, no subprocess, no file I/O) and — for
API-level tests — override FastAPI's `get_db` dependency so no test can
ever read or write the developer's real `backend/data/chintu.db`. Every
test that constructs its own `TestClient(create_app())` (e.g. after
monkeypatching env vars) must go through `make_test_client()`, never a bare
`TestClient(create_app())`, for this isolation to hold — enforced by
convention today (see the comment on `make_test_client`), not tooling.

**This guarantee only covers `Depends(get_db)`-based access.**
`036_Backup_Restore`'s `BackupService` reads `settings.database_url`
directly via raw `sqlite3` connections — by necessity, since a restore
has to touch the literal live database file, not an ORM session — which
bypasses the `get_db` override entirely. This was discovered when a
manual smoke test through `make_test_client()` briefly touched the real
`backend/data/chintu.db` before being caught (see that feature's own "A
critical test-isolation gap found and fixed"). Fixed centrally:
`make_test_client()` now also swaps `app.state.backup_service` for one
pointed at a temp file/directory, restoring the "never touch the real
database" guarantee for this feature too. Any future service that reads
`DATABASE_URL`/a live file path directly instead of through `get_db`
needs the same treatment — `get_db` overriding alone is not sufficient
isolation for it.

## Not implemented yet

- `037_User_Profiles` added real `users`/`user_settings` tables (see
  above) and a `/users/me`-scoped self-service surface, but that's the
  full extent of it: `context_facts` (`033_Context_Memory`), `reminders`
  (`017_Reminders`), `alarms` (`018_Alarms`), `todos` (`019_Todo`),
  `shopping_items` (`020_Shopping_List`), `notes` (`021_Notes`), and
  `notifications` (`029_Notifications`) all still keep the same
  household-wide-not-per-user shape — none of them gained a `user_id`
  column, and `GET /api/v1/settings` is the only endpoint besides
  `users`'s own that a session changes the response of. See
  `docs/features/037_User_Profiles.md`'s own "Non-goals".
- No composite indexes or foreign keys — `settings`, `context_facts`,
  `reminders`, `alarms`, `todos`, `shopping_items`, `notes`, `secrets`,
  and `notifications` remain nine independent tables; nothing has needed
  to relate them to each other (in particular, a to-do item is not
  linked to a reminder, a shopping item is deliberately not a shared
  model with a to-do item, a note is not linked to either, and a
  notification carries only a free-text `source` tag rather than a real
  foreign key back to whatever reminder/alarm/etc. produced it — see
  `docs/features/019_Todo.md`'s "Non-goals", `020_Shopping_List.md`'s
  "Precondition check", `021_Notes.md`'s "Non-goals", and
  `029_Notifications.md`'s "Non-goals"), and Phase 4's remaining new
  models are expected to be independent of all nine too, not FK-linked,
  until an actual need for a join arises.
- No dedicated full-text-search index (`FTS5` or similar) for `notes` —
  a plain `LIKE` filter is sufficient at this table's expected scale;
  see `docs/features/021_Notes.md`'s "Non-goals".
