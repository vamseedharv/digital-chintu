# 019 Todo

## Status: Done

Create/list/update/delete/complete to-do items with an optional due date.
Continues Phase 4 (Productivity), after `017_Reminders`/`018_Alarms`.

## Precondition check (stated explicitly, per the brief's own precondition)

The brief asked this feature to reuse `017`'s DB/Alembic pattern, and to
decide explicitly whether a scheduler dependency is needed (only if
due-date reminders are in scope).

**The DB/Alembic pattern is reused exactly.** `todos` is the **fifth**
real table — a straight-line Alembic continuation (`0005` revises `0004`,
same as `0002`→`0001`, `0003`→`0002`, `0004`→`0003`), no new migration
tooling. It reuses `reminders`'/`alarms`' surrogate integer primary key
convention (a to-do item has no natural unique key of its own), and the
same repository/service split, `_ensure_utc` SQLite-naive-round-trip
handling, and validation helpers (`validate_short_text`) `017` already
established.

**Due-date notifications are explicitly *not* in scope — decided here,
not left ambiguous.** `due_at` is optional and exists only for the user's
own sorting/overdue display. Three reasons:

1. `017_Reminders`' own "Non-goals" section already anticipated this
   feature and ruled it out from its side: *"No due-date reminders tied
   to other Phase 4 features (todos, shopping list) — those don't exist
   yet; this is a standalone reminder, not a due-date attached to
   something else."* Building scheduler-driven due-date notifications
   into `019` would mean two features independently solving "notify me
   at time X" — duplicated logic this codebase's own conventions (see
   `018_Alarms`' explicit reuse of `017`'s scheduler/`NotificationSink`
   rather than inventing a second mechanism) argue against.
2. A to-do list's core value is the checklist itself; a due date is
   commonly used for sorting/prioritizing and flagging something overdue,
   not for an active push at a specific instant the way a reminder or
   alarm is.
3. If a user genuinely wants to be *notified* at a specific time about
   something, `017_Reminders` already does exactly that — nothing stops
   a user from creating a reminder titled after a to-do item today, and a
   future feature could link the two without changing this table's core
   shape (see "Non-goals" below).

Consequently: **no scheduler job, no `NotificationSink` dependency, no
`app/core/todos/` runtime, no `app/main.py` lifespan changes.** This is a
straightforward CRUD feature layered on the existing Alembic/DB setup —
simpler than `017`/`018`, not a smaller version of the same shape.

## Objective

Give the assistant a working to-do list — add an item (with an optional
due date), see it on the Dashboard, mark it done, edit or delete it —
without re-deriving any of `017`/`018`'s already-proven persistence
pattern.

## Scope

- CRUD + complete for to-do items (`title`, optional `description`,
  optional `due_at`), backed by a new `todos` table.
- A REST API and a real Dashboard widget (list, create, inline edit,
  complete, delete), replacing the existing `PlaceholderWidget`.
- Overdue display: a past-due, incomplete item is visually flagged in the
  widget — client-side only, no server-side notification.

## User Stories

- As a user, I add a to-do item with just a title, and it appears in the
  Dashboard's To-do widget immediately.
- As a user, I can optionally give an item a due date; once that date has
  passed and the item isn't complete, the widget marks it "Overdue".
- As a user, I can mark an item complete, edit its title/due date inline,
  or delete it, without leaving the Dashboard.
- As a user, I can clear a due date I previously set, going back to "no
  due date" — a real, intentional state distinct from never having set
  one.

## Functional Requirements

1. `app/domain/todos.py` — `Todo` (id, title, description, due_at,
   completed, created_at, updated_at). `due_at` is nullable and read by
   nothing but the API response / widget display — no `get_due`/
   `pop_due_*`-shaped method anywhere in this feature (contrast with
   `app/repositories/reminder_repository.py`'s `get_due`).
2. `app/db/models.py`'s `TodoModel` / `alembic/versions/
   0005_create_todos_table.py` — the `todos` table (see Database).
3. `app/repositories/todo_repository.py` — plain CRUD. `update()` takes a
   `due_at_provided: bool` flag alongside `due_at` so "clear the due
   date" (`due_at=None` explicitly sent) is distinguishable from "leave
   it unchanged" (field omitted) — the one place this feature's update
   shape differs from `ReminderRepository.update()`, since
   `remind_at` is never optional/clearable there.
4. `app/services/todo_service.py` — validates `title` (non-blank, ≤200
   chars), `description` (≤2000 chars, optional), and `due_at` (if
   provided and non-null, must be timezone-aware; normalized to UTC —
   same rule `ReminderService._validate_remind_at` applies, reused for
   consistency even though nothing schedules against it).
5. `GET`/`POST`/`GET/{id}`/`PATCH`/`DELETE /api/v1/todos[/{id}]` — see
   APIs. "Complete" is `PATCH {"completed": true}`; clearing a due date
   is `PATCH {"due_at": null}` — both partial-update shapes `017`/`008`
   already established, extended here to support a genuinely nullable,
   clearable field for the first time.
6. `frontend-dashboard/src/components/dashboard/TodoWidget.tsx` — a real
   Dashboard widget (not a `PlaceholderWidget`): an add form (title +
   optional due date), a list (checkbox to complete, inline edit,
   delete, an "Overdue" badge for past-due incomplete items), replacing
   the widget's placeholder in `DashboardPage.tsx`.

## Why no polling (unlike `RemindersWidget`)

`RemindersWidget` polls every 5s because the scheduler can change a
reminder's `fired_at` in the background, independent of the browser
tab viewing it. Nothing analogous exists here: a to-do item only ever
changes through a create/update/delete call the widget's own client
makes — there is no background process that could mutate `todos` between
user actions. `useTodos.ts` therefore just refetches after each mutation,
with no `setInterval`. This was a deliberate simplification, not an
oversight — see the hook's own module docstring.

## Non-goals

No due-date-triggered notifications (see "Precondition check" above) —
this is the feature's central scope decision, not an oversight. No
recurring to-do items (daily, weekly, etc.) — a single item, same
single-instance limitation `017`'s `remind_at` has for reminders. No
priority/category/tags/sub-tasks. No linking a to-do item to a reminder
— a user who wants an active notification creates a `017` reminder
directly; nothing here prevents that today, and a future feature could
add an explicit link without changing this table's shape. No
Settings-page integration or configurable knobs — there is nothing to
configure (no interval, no sink) unlike `017`/`018`. No per-user to-do
lists — one household-wide list, the same limitation `008`/`017`/`018`/
`033` all already accept (`037_User_Profiles` unstarted).

## Non-functional Requirements

- Cross-platform: SQLite via the same SQLAlchemy/Alembic setup already
  proven on Raspberry Pi, Linux, Windows, and Docker.
- Dark/light theme support: the To-do widget follows the same Tailwind
  `dark:` conventions every other dashboard widget uses.
- No paid services required.
- Independently testable: no scheduler, no notification sink, no
  background task — every layer (repository/service/API) is testable
  with a plain in-memory DB session, same as `017`/`018`'s own
  repository/service layers.
- Fails soft: the REST API never 500s on a validation failure (422) or a
  missing to-do item (404).

## Backend Design

- `app/domain/todos.py`: pure contract, no dependency on the rest of the
  app — deliberately does **not** depend on `app/domain/notifications.py`
  (contrast with `017`'s domain layer, which pairs `reminders.py` with
  `notifications.py`).
- `app/db/models.py`'s `TodoModel`: generic surrogate-key row, no index
  beyond the primary key — same "small table, full scan is fine at this
  scale" reasoning every other table here already established.
- `app/repositories/todo_repository.py`: plain CRUD, no business rules —
  mirrors `reminder_repository.py`'s own split, plus the
  `due_at_provided` distinction described in Functional Requirement #3.
  `get_all()` orders by `due_at` with undated items last (SQLite
  `ORDER BY due_at IS NULL, due_at`), so the closest-due item leads the
  list.
- `app/services/todo_service.py`: validates before delegating; no
  `pop_due_*`-shaped method (see "Precondition check").
- `app/api/v1/endpoints/todos.py`: standard CRUD + partial-update shape,
  a `TodoService` resolved fresh per-request via
  `Depends(get_todo_service)` (`app/api/v1/deps.py`) — same pattern
  every other service here uses. `_due_at_from_body` uses Pydantic's
  `model_fields_set` to distinguish an omitted `due_at` from an
  explicitly-sent `null`.
- `app/main.py`: **unchanged.** No runtime to construct, no lifespan
  hook to add, no scheduler job to register — this feature's entire
  backend footprint is the domain/repository/service/API layers plus the
  migration.

## Database

The fifth real table, `todos` — see Functional Requirement #2 and
[03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md) (updated
alongside this feature). No foreign key to any other table — every table
in this app remains independent.

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as `reminders`/`alarms`. |
| `title` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `description` | `TEXT`, nullable | Optional; `NULL` means "not provided". |
| `due_at` | `DATETIME`, nullable | Optional; when present, always stored as UTC (service-validated, same rule as `reminders.remind_at`) — but read by nothing but API responses/the widget. `NULL` means "no due date", a real, distinct, clearable state. |
| `completed` | `BOOLEAN`, not null, default `false` | User action. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, same pattern as every other table. |

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/todos` | — | `{"todos": [Todo, ...]}` | Ordered by `due_at` (nulls last). |
| `POST` | `/api/v1/todos` | `{"title": str, "description": str \| null, "due_at": str \| null}` | `Todo` | `201`. `due_at`, if present and non-null, must be timezone-aware; `422` otherwise. |
| `GET` | `/api/v1/todos/{id}` | — | `Todo` | `404` if missing. |
| `PATCH` | `/api/v1/todos/{id}` | Partial update — any of `title`/`description`/`due_at`/`completed` | `Todo` | `404` if missing; `422` on invalid fields. `{"completed": true}` marks complete; `{"due_at": null}` clears the due date; omitting `due_at` leaves it unchanged. |
| `DELETE` | `/api/v1/todos/{id}` | — | `204 No Content` | `404` if missing. |

`Todo` response shape: `{"id", "title", "description", "due_at",
"completed", "created_at", "updated_at"}` (ISO-8601 UTC timestamps).

## WebSocket Events

None — same as `017`/`018`. The Dashboard widget refetches after its own
mutations (see "Why no polling" above); unlike reminders/alarms, there is
no background process that could change a to-do item's state between
those calls, so even polling would be unnecessary here.

## Configuration

None. Unlike `017`/`018`, there is no interval to tune and no
notification sink to select — this feature introduces zero new settings.

## Testing

- **Unit**: `test_todo_repository.py` (CRUD, `get_all` ordering with
  undated items last, the `due_at_provided` clear-vs-unchanged
  distinction), `test_todo_service.py` (validation — blank/over-length
  title, over-length description, naive-`due_at` rejection, UTC
  normalization from a non-UTC offset, set/clear/leave-unchanged
  semantics for `due_at`) — 100% coverage on every new module.
  `test_migrations.py` gained two tests for the new `0005` revision.
  Frontend: `TodoWidget.test.tsx` (render, empty state, listing, the
  "Overdue" badge shown/hidden correctly — including for a completed
  past-due item, which must **not** show it — submit, complete-toggle,
  delete, inline edit, load-error state).
- **Integration** (`test_todos_api.py`): the full REST surface
  (create/list/get/update/delete, `201`/`404`/`422`), OpenAPI schema
  coverage, and explicit coverage of setting/clearing a due date via
  `PATCH` (`{"due_at": "..."}` then `{"due_at": null}`).

## Manual QA

1. Add a to-do item with just a title via the Dashboard widget — confirm
   it appears immediately with no due date shown.
2. Add a to-do item with a due date in the past — confirm it shows an
   "Overdue" badge.
3. Mark that item complete — confirm the "Overdue" badge disappears
   immediately (client-side, no reload needed) and stays gone after a
   reload.
4. Edit an item's title/due date inline — confirm the change persists
   after a reload.
5. Clear a previously-set due date via inline edit — confirm the item
   shows no due date afterward, not a stale one.
6. Delete an item — confirm it disappears and a following `GET` on its
   id returns `404`.
7. Create a to-do item with a naive `due_at` (no timezone offset)
   directly against the API — confirm `422`, not a crash or silent
   misinterpretation.
8. Restart the backend — confirm to-do items and their completed/overdue
   state are unchanged (durable storage, no scheduler state to lose).

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (To-do widget).
- No paid services required.
- Feature is independently testable without any scheduler or
  notification infrastructure.

## Definition of Done

- `backend/app/domain/todos.py`, `app/db/models.py` (extended),
  `alembic/versions/0005_create_todos_table.py`,
  `app/repositories/todo_repository.py`,
  `app/services/todo_service.py`,
  `app/api/v1/endpoints/todos.py` (registered in `router.py`),
  `app/api/v1/deps.py` (extended). No `app/main.py`/`app/core/config.py`/
  `.env.example` changes — see "Precondition check".
- `frontend-dashboard/src/api/todos.ts`/`useTodos.ts`,
  `components/dashboard/TodoWidget.tsx`, wired into `DashboardPage.tsx`
  (replacing the `PlaceholderWidget`), i18n keys added (English +
  Spanish).
- Backend tests: `test_todo_repository.py`, `test_todo_service.py` (unit
  — 100% coverage on every new module), `test_migrations.py` (extended),
  `test_todos_api.py` (integration) — full suite at 618 passed (the same
  9 pre-existing environment-dependent failures already documented since
  `015`/`016`/`031`/`032`/`033`/`034`/`017`/`018` — this dev venv has the
  `voice` extras genuinely installed, which those specific tests'
  docstrings require to be *absent* to exercise their real fail-soft
  path — not a regression introduced here). Frontend: `TodoWidget.test.tsx`,
  extended `DashboardPage.test.tsx`/`App.test.tsx` — full suite at 198
  passed.
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend (see Manual QA
  above).
- `docs/architecture/03_DATABASE_DESIGN.md` updated with the `todos`
  schema. `docs/SDS/04_Productivity/042_Todo.md` fleshed out.
- `ROADMAP.md`'s Phase 4 entry updated (`019` done; `020`-`022` not
  started). `CHANGELOG.md` updated.

## Sources

- This repo's own `017_Reminders`/`018_Alarms` precedent — the primary
  source: the repository/service split, the surrogate-key convention,
  the generic-table-with-no-premature-indexing reasoning, and the
  "define what's genuinely new vs. what's reused" discipline `018`
  modeled when it reused `017`'s `NotificationSink` rather than
  inventing a second one. Applied here in the opposite direction: the
  explicit decision *not* to reuse the scheduler/notification
  infrastructure, because this feature's due dates aren't the same kind
  of thing as a reminder's `remind_at`.

## Git

Branch `feature/019-todo` (on top of `feature/018-alarms`). Conventional
commits. `CHANGELOG.md` updated.
