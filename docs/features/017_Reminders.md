# 017 Reminders

## Status: Done

Create/list/update/delete/complete reminders, each firing at a scheduled
time via the scheduler's first real job. Starts Phase 4 (Productivity).

## Precondition check (stated explicitly, per this feature's own precondition)

The brief's precondition asked this feature to "introduce Alembic + the
first SQLAlchemy model here" and register/verify the scheduler's first
real job, since `018`-`022` all build on it.

**The Alembic/first-model half is already done — twice over, both ahead
of Phase 4.** `008_Settings` introduced Alembic and the first real table
(`settings`); `033_Context_Memory` (Phase 3) added the second
(`context_facts`) — see [BACKLOG.md](../../BACKLOG.md)'s "Resolved ahead
of schedule" and [03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md).
`reminders` (this feature) is the **third** table, not the first, and
Alembic migration `0003` is a straight-line continuation of `0001`/`0002`
— no new migration tooling to introduce, no new pattern to invent. It
does introduce one genuine first: the first table with a surrogate
integer primary key (`settings`/`context_facts` are both keyed by a
natural string), since a reminder has no natural unique key of its own.

**The scheduler job registration half is genuinely new and is this
feature's real deliverable.** `backend/app/core/scheduler.py` has been
wired into the app's lifespan since `001_Project_Setup` but has never run
a job — [BACKLOG.md](../../BACKLOG.md)'s "Before Phase 4" item tracked
this explicitly. `017` closes that item: `ReminderRuntime` registers the
scheduler's first recurring job (a due-check sweep), and this is where
"does a scheduled job survive a restart" gets verified for real, for the
first time in this codebase (see Manual QA).

## Objective

Give the assistant a working reminders list — create one, see it fire a
notification at the scheduled time, mark it done or edit/delete it — via
the durable storage and (now-proven) scheduler infrastructure `018`-`022`
will all build on.

## Scope

- CRUD + complete for reminders (`title`, optional `description`,
  `remind_at`), backed by a new `reminders` table.
- A recurring scheduler job that finds due reminders and delivers a
  notification for each.
- A REST API and a real Dashboard widget (list, create, inline edit,
  complete, delete).
- A notification delivery **interface** (`NotificationSink`) that
  `029_Notifications` (unstarted) will later implement for real; this
  feature ships a logging stand-in (see "Notification delivery" below).

## Notification delivery (stub for 029)

`029_Notifications` hasn't started, so there's no real, user-facing
notification surface (toast, push, etc.) yet. Rather than inventing that
feature's scope here, `017` defines the interface it will implement
against and ships an honest stand-in:

- `app/domain/notifications.py` — `Notification` (title, body) and
  `NotificationSink` (a `Protocol` with one method,
  `async def notify(self, notification: Notification) -> None`).
- `app/core/notifications/logging_sink.py` — `LoggingNotificationSink`,
  the only implementation today: logs at INFO level. Visible in server
  logs, **not** a real user-facing delivery mechanism — deliberately
  named and documented as a stand-in, not dressed up as a finished
  feature.
- `ReminderRuntime` depends on the `NotificationSink` interface, not the
  logging implementation directly — `029_Notifications` swaps in a real
  implementation (constructed in `main.py`'s `create_app()`) without
  `017`'s own code changing at all.
- The Dashboard widget itself shows a small "Notified" indicator once a
  reminder's `fired_at` is set (and polls periodically to pick this up)
  — a lightweight, honest visual signal that something happened,
  distinct from a real push notification `029` will eventually add.

## User Stories

- As a user, I create a reminder with a title and a time, and it appears
  in the Dashboard's Reminders widget immediately.
- As a user, at the scheduled time, the assistant logs a notification for
  it (see "Notification delivery" above) and the widget shows it as
  notified.
- As a user, I can mark a reminder complete, edit its title/time inline,
  or delete it, without leaving the Dashboard.
- As an operator, restarting the backend never loses a reminder or
  duplicates a notification — the due-check sweep re-discovers whatever's
  actually due from the durable `reminders` table, not from any
  in-memory/APScheduler-internal state that a restart would otherwise
  lose.

## Functional Requirements

1. `app/domain/reminders.py` — `Reminder` (id, title, description,
   remind_at, completed, fired_at, created_at, updated_at). `completed`
   (user action) and `fired_at` (system action) are independent: a
   reminder can fire before being marked complete, or be marked complete
   before it ever fires (in which case it's simply never notified — see
   Functional Requirement #4).
2. `app/db/models.py`'s `ReminderModel` / `alembic/versions/
   0003_create_reminders_table.py` — the `reminders` table (see Database).
3. `app/repositories/reminder_repository.py` — plain CRUD plus
   `get_due(now)` (due, unfired, incomplete) and `mark_fired(id, fired_at)`.
4. `app/services/reminder_service.py` — validates `title` (non-blank,
   ≤200 chars), `description` (≤2000 chars, blank allowed — "no
   description" is a real value), and `remind_at` (must be timezone-aware;
   normalized to UTC — see "Timezone handling" below). `pop_due_reminders()`
   finds due/unfired/incomplete reminders and marks each fired *before*
   returning them — see "Delivery semantics".
5. `app/core/reminders/runtime.py`'s `ReminderRuntime` — registers a
   single recurring APScheduler job (`REMINDER_CHECK_INTERVAL_SECONDS`,
   default 30s) that calls `pop_due_reminders()` and delivers a
   `Notification` for each result via the injected `NotificationSink`.
   Poll-based, not one APScheduler job per reminder — see "Why a
   recurring sweep, not per-reminder jobs" below.
6. `POST`/`GET`/`PATCH`/`DELETE /api/v1/reminders[/{id}]` — see APIs.
   "Complete" is `PATCH {"completed": true}`, not a separate endpoint —
   the same partial-update shape `008`/`033` already established.
7. `frontend-dashboard/src/components/dashboard/RemindersWidget.tsx` — a
   real Dashboard widget (not a `PlaceholderWidget`): an add form, a list
   of reminders (checkbox to complete, inline edit, delete, a "Notified"
   badge once fired), polling every 5s so a reminder the scheduler just
   fired shows up without a manual reload.

## Delivery semantics

`pop_due_reminders()` marks a reminder fired *before* the notification
sink is called, not after. This means a `NotificationSink` failure (e.g.
`029`'s real implementation temporarily down) risks a **missed**
notification, never a **duplicate** one — the reminder won't be
re-offered on the next sweep either way, so the safer failure mode is the
one that doesn't spam. `ReminderRuntime.check_due_reminders_now()` also
fails soft around each individual `notify()` call (one failing sink call
never stops the sweep from processing the rest, or crashes the scheduled
job) — logged via `logger.exception`, the same standard every event-bus
listener in this codebase already holds itself to.

## Why a recurring sweep, not per-reminder jobs

APScheduler could instead register one one-shot job per reminder, timed
for its exact `remind_at`. Rejected: those jobs live in APScheduler's own
in-memory/job-store state, which would need APScheduler's own persistent
jobstore (e.g. `SQLAlchemyJobStore`) — a second piece of infrastructure —
to survive a restart. A single recurring sweep against the already-durable
`reminders` table gets the same restart-survival guarantee for free: the
scheduled time lives in a real DB row, so a fresh process simply
rediscovers whatever's due on its very first tick. The trade-off: a
reminder can fire up to `REMINDER_CHECK_INTERVAL_SECONDS` late, not to
the second — acceptable for a reminder (not a precision alarm; see
`018_Alarms`, unstarted, for where second-level timing might actually
matter) and the default (30s) keeps that lateness small without polling
so often it matters at this scale.

## Timezone handling

`remind_at` must be timezone-aware — both the API layer
(`app/api/v1/endpoints/reminders.py`'s `_validate_remind_at`) and the
service layer (`ReminderService._validate_remind_at`, defense-in-depth
for anything calling the service directly) reject a naive datetime with
a clear `422`/`ValueError` rather than guessing what timezone it was
meant in. Every accepted value is normalized to UTC before storage. The
Dashboard widget's `<input type="datetime-local">` (inherently naive —
"the browser's local time") is converted to a real UTC ISO string
client-side (`new Date(value).toISOString()`) before it ever reaches the
API — the browser does the local-to-UTC conversion using the fact that
it alone actually knows the user's local timezone; the backend never has
to guess or maintain a per-user timezone setting (none exists —
`037_User_Profiles` is unstarted, same "no per-user concept yet"
limitation `008`/`033` already accept for themselves).

One SQLite-specific wrinkle, documented in
`reminder_repository.py`'s own module docstring: SQLite has no native
timezone-aware datetime type, so a value stored as UTC-aware round-trips
back out of the DB as *naive* (a pre-existing quirk of every `DateTime`
column in this app, just never visible before since nothing previously
compared one of those timestamps for exact equality). This doesn't affect
the `remind_at <= now` due-check's correctness (SQLAlchemy's SQLite
bind-parameter processing strips tzinfo from the bound `now` the same way
it strips it from the stored column, so both sides compare consistently)
— but the repository re-attaches UTC tzinfo on every read (`_ensure_utc`)
so API responses correctly serialize as real UTC timestamps, not
ambiguous naive ones.

## Non-goals

No recurring/repeating reminders (daily, weekly, etc.) — `remind_at` is a
single point in time; a future feature can add a recurrence rule without
changing this table's core shape. No snooze. No priority/category/tags.
No due-date reminders tied to other Phase 4 features (todos, shopping
list) — those don't exist yet (`019`/`020`, unstarted); this is a
standalone reminder, not a due-date attached to something else. No real
push/toast notification — see "Notification delivery" above; that's
`029_Notifications`'s job. No Settings-page integration or DB-overridable
knobs — `REMINDER_CHECK_INTERVAL_SECONDS` is an env-only deployment knob,
the same tier as the voice pipeline's audio-buffer settings, not a
per-user preference. No per-user reminders — one household-wide list,
same limitation `008`/`033` already accept (`037_User_Profiles`
unstarted). No second-level firing precision — see "Why a recurring
sweep" above.

## Non-functional Requirements

- Cross-platform: SQLite via the same SQLAlchemy/Alembic setup already
  proven on Raspberry Pi, Linux, Windows, and Docker; APScheduler is
  already a base dependency (wired since `001_Project_Setup`).
- Dark/light theme support: the Reminders widget follows the same
  Tailwind `dark:` conventions every other dashboard widget uses.
- No paid services required.
- Independently testable: `ReminderRuntime`'s scheduler is injectable
  (a plain `AsyncIOScheduler()`, never started, is enough for unit
  tests), its DB session factory is injectable, and its notification
  sink is a fake in every test — no real scheduler timing or real
  notification delivery needed to prove the logic.
- Fails soft: a due-check sweep never crashes the scheduler (a raising
  notification sink is caught and logged, not propagated); the REST API
  never 500s on a validation failure (422) or a missing reminder (404).

## Backend Design

- `app/domain/reminders.py` / `app/domain/notifications.py`: pure
  contracts, no dependency on the rest of the app.
- `app/db/models.py`'s `ReminderModel`: generic surrogate-key row, no
  index beyond the primary key — same "small table, full scan is fine at
  this scale" reasoning `settings`/`context_facts` already established
  (a household's reminder count is expected to stay small).
- `app/repositories/reminder_repository.py`: plain CRUD, no business
  rules — mirrors `settings_repository.py`'s/`context_memory_repository.py`'s
  own split. Handles the SQLite naive-round-trip wrinkle (see "Timezone
  handling").
- `app/services/reminder_service.py`: validates before delegating;
  `pop_due_reminders()` is the other half of this feature's actual
  scope, not just a CRUD validator.
- `app/core/reminders/runtime.py`'s `ReminderRuntime`: the scheduler-job
  registration piece, structured like every other runtime in this
  codebase (`start()`/`stop()`, injectable dependencies) but with no
  event-bus subscription — its only "input" is the DB's own state,
  discovered by direct query on each sweep, not a pushed event. Its
  `get_db_session` is resolved fresh via `app/main.py`'s
  `_make_db_session_factory`, the same "resolve fresh, don't cache at
  construction" precedent `_make_app_name_resolver` already established
  — so a test can swap the installed `get_db` override after
  `create_app()` and have the scheduled job (not just HTTP requests) use
  it too.
- `app/main.py`: constructs one `ReminderRuntime` (backed by the shared
  `scheduler`, a `LoggingNotificationSink`, and
  `settings.reminder_check_interval_seconds`) in `create_app()`, started/
  stopped in `lifespan()` after everything else (it depends only on the
  scheduler and the DB, not on any voice/intent runtime) and stopped
  before the scheduler itself shuts down.
- `app/api/v1/endpoints/reminders.py`: standard CRUD + partial-update
  shape, a `ReminderService` resolved fresh per-request via
  `Depends(get_reminder_service)` (`app/api/v1/deps.py`) — same pattern
  `SettingsService`/`ContextMemoryService` already use, since this
  service (unlike `ReminderRuntime`) is genuinely request-scoped.

## Database

The third real table, `reminders` — see Functional Requirement #2 and
[03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md) (updated
alongside this feature). No foreign key to `settings`/`context_facts` —
all three tables remain independent; nothing has needed to join them.

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | The first surrogate-key table in this app — `settings`/`context_facts` both use a natural string key instead. |
| `title` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `description` | `TEXT`, nullable | Optional; blank string is a real "no description" value, distinct from `NULL` (not provided in a partial update). |
| `remind_at` | `DATETIME`, not null | Always stored as UTC (see "Timezone handling"). |
| `completed` | `BOOLEAN`, not null, default `false` | User action — independent of `fired_at`. |
| `fired_at` | `DATETIME`, nullable | System action — set by the scheduler's due-check sweep; `NULL` means not yet fired. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, same pattern as `settings`/`context_facts`. |

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/reminders` | — | `{"reminders": [Reminder, ...]}` | Ordered by `remind_at`. |
| `POST` | `/api/v1/reminders` | `{"title": str, "description": str \| null, "remind_at": str}` | `Reminder` | `201`. `remind_at` must be timezone-aware; `422` otherwise. |
| `GET` | `/api/v1/reminders/{id}` | — | `Reminder` | `404` if missing. |
| `PATCH` | `/api/v1/reminders/{id}` | Partial update — any of `title`/`description`/`remind_at`/`completed` | `Reminder` | `404` if missing; `422` on invalid fields. `{"completed": true}` is how a reminder is marked complete. |
| `DELETE` | `/api/v1/reminders/{id}` | — | `204 No Content` | `404` if missing. |

`Reminder` response shape: `{"id", "title", "description", "remind_at",
"completed", "fired_at", "created_at", "updated_at"}` (ISO-8601 UTC
timestamps).

## WebSocket Events

None. The Dashboard widget polls (`GET /api/v1/reminders` every 5s) —
see "Notification delivery" above for why this is an acceptable interim
choice rather than a real push mechanism.

## Configuration

One new env-only setting (`app/core/config.py`), the same deployment-knob
tier as the voice pipeline's audio-buffer settings — not
DB-overridable (see Non-goals):

| Setting | Env var | Type | Default |
|---|---|---|---|
| Scheduler due-check interval | `REMINDER_CHECK_INTERVAL_SECONDS` | `float` (1.0-3600.0) | `30.0` |

## Testing

- **Unit**: `test_reminder_repository.py` (CRUD, `get_due` filtering —
  past/future/already-fired/completed, ordering, `mark_fired`),
  `test_reminder_service.py` (validation — blank/over-length title,
  over-length description, naive-`remind_at` rejection, UTC
  normalization from a non-UTC offset, `pop_due_reminders` marking fired
  exactly once), `test_reminder_runtime.py` (job registration/removal
  via a real un-started `AsyncIOScheduler`, `check_due_reminders_now()`
  against a fake notification sink — success, no-description body,
  future-reminder skip, a raising sink not crashing the sweep, multiple
  due reminders all notified — **and** a real end-to-end test starting an
  actual running scheduler with a 0.1s interval and waiting for its
  first real tick, proving the scheduled callback itself is wired up, not
  just the sweep function called directly), `test_logging_notification_sink.py`.
  `test_migrations.py` gained two tests for the new `0003` revision.
  Frontend: `RemindersWidget.test.tsx` (render, empty state, listing,
  the "Notified" badge shown/hidden correctly, submit, complete-toggle,
  delete, inline edit, load-error state).
- **Integration** (`test_reminders_api.py`): the full REST surface
  (create/list/get/update/delete, `201`/`404`/`422`), OpenAPI schema
  coverage, and — proving this feature's own "scheduler job registration
  + persistence-survives-restart verification" deliverable — a test that
  creates a past-due reminder through the real REST API and runs the
  real app's `ReminderRuntime.check_due_reminders_now()` directly,
  confirming it comes back fired.
- **E2E** (`tests/e2e/reminders.spec.ts`): the create-and-fire happy path
  against the real dev backend and a real (sped-up,
  `REMINDER_CHECK_INTERVAL_SECONDS=2` for this test run only — see
  `playwright.config.ts`) scheduler: creates a reminder due "now" through
  the UI, waits for the widget's own polling to show the "Notified"
  badge once the real scheduler job fires it, then cleans up (this test
  drives the real, shared dev database, same as `e2e/smoke.spec.ts`).

## Manual QA

1. Create a reminder due one minute from now via the Dashboard widget —
   confirm it appears immediately.
2. Wait for `REMINDER_CHECK_INTERVAL_SECONDS` (default 30s) past the due
   time — confirm the server log shows a `Notification: ...` line and the
   widget (after its own next poll) shows the "Notified" badge.
3. **Restart the backend process** (same `DATABASE_URL` file) — confirm
   the scheduler's job re-registers (`Added job "ReminderRuntime._check_due_reminders"`
   in the startup log) and both the already-fired reminder and any
   still-pending one report the correct state afterward (this is `017`'s
   own "persistence survives a restart" deliverable, verified against a
   real process, not just a test).
4. Mark a reminder complete via the checkbox — confirm it's reflected
   immediately and stays checked after a reload.
5. Edit a reminder's title/time inline — confirm the change persists.
6. Delete a reminder — confirm it disappears and a following `GET` on its
   id returns `404`.
7. Create a reminder with a naive `remind_at` (no timezone offset)
   directly against the API — confirm `422`, not a crash or silent
   misinterpretation.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (Reminders widget).
- No paid services required.
- Feature is independently testable without a real scheduler interval
  elapsing or a real notification surface existing.

## Definition of Done

- `backend/app/domain/{reminders,notifications}.py`, `app/db/models.py`
  (extended), `alembic/versions/0003_create_reminders_table.py`,
  `app/repositories/reminder_repository.py`,
  `app/services/reminder_service.py`,
  `app/core/notifications/logging_sink.py`,
  `app/core/reminders/runtime.py`,
  `app/api/v1/endpoints/reminders.py` (registered in `router.py`),
  `app/api/v1/deps.py` (extended), `app/core/config.py` (one new
  setting), `app/main.py` wiring, `.env.example` updated.
- `frontend-dashboard/src/api/reminders.ts`/`useReminders.ts`,
  `components/dashboard/RemindersWidget.tsx`, wired into
  `DashboardPage.tsx` (replacing the `PlaceholderWidget`), i18n keys
  added (English + Spanish), `src/api/client.ts` gained `apiDelete`.
- Backend tests: `test_reminder_repository.py`, `test_reminder_service.py`,
  `test_reminder_runtime.py`, `test_logging_notification_sink.py` (unit —
  100% coverage on every new module), `test_migrations.py` (extended),
  `test_reminders_api.py` (integration) — full suite at 468 passed (the
  same 9 pre-existing environment-dependent failures already documented
  since `031`/`032`/`015`/`016`/`033`/`034` — this dev venv has the
  `voice` extras genuinely installed, which those specific tests' own
  docstrings require to be *absent* to exercise their real fail-soft
  path — not a regression introduced here). Frontend:
  `RemindersWidget.test.tsx`, extended `DashboardPage.test.tsx`/
  `App.test.tsx` — full suite at 178 passed.
- E2E: `tests/e2e/reminders.spec.ts` passing against a real dev backend
  with a real (sped-up) scheduler; the full existing E2E suite (10 tests)
  still passes.
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend, **including a real
  process restart** proving persistence survival (see Manual QA above).
- `docs/architecture/03_DATABASE_DESIGN.md` updated with the `reminders`
  schema. `docs/SDS/04_Productivity/040_Reminders.md` fleshed out.
- `ROADMAP.md`'s Phase 4 marked started (`017` done; `018`-`022` not
  started). `BACKLOG.md`'s "Before Phase 4" scheduler item checked off.

## Sources

- This repo's own `008_Settings`/`033_Context_Memory`/`016_Session_Memory`/
  `034_Search` precedent — the primary source: the repository/service
  split, the generic-table-with-no-premature-indexing reasoning, the
  "define an interface a later feature will implement, ship an honest
  stub now" pattern (mirroring `034`'s own SearXNG-vs-nothing framing,
  applied here to notifications instead of search), and the
  "resolve dependencies fresh, don't cache at construction" test-seam
  precedent all come directly from those features' own documented
  decisions.
- [APScheduler documentation](https://apscheduler.readthedocs.io/) for
  the `AsyncIOScheduler`/interval-trigger API shape.

## Git

Branch `feature/017-reminders` (on top of `feature/034-search`).
Conventional commits. CHANGELOG updated.
