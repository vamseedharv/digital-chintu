# 040 Reminders

Status: **implemented** — see
[docs/features/017_Reminders.md](../../features/017_Reminders.md) for the
full design rationale (the Alembic/first-model precondition check, the
scheduler-sweep-vs-per-reminder-jobs decision, the notification stub
interface, timezone handling). This document is the domain-area
reference; the feature doc is the authoritative "why."

## Purpose

A reminders list that fires a notification at a scheduled time — the
first Phase 4 (Productivity) feature, and the first real consumer of the
scheduler (`backend/app/core/scheduler.py`, wired since
`001_Project_Setup`, idle until now).

## Context

Builds on the durable-storage pattern `008_Settings`/`033_Context_Memory`
already established (SQLite via SQLAlchemy, migrated with Alembic) —
`reminders` is the third real table, not the first (see the feature
doc's "Precondition check"). Defines a `NotificationSink` interface
`029_Notifications` (unstarted) will later implement for real; ships a
logging stand-in in the meantime (see the feature doc's "Notification
delivery").

## User Stories

- As a user, I create a reminder with a title and a time, and it appears
  on the Dashboard immediately.
- As a user, at the scheduled time, the reminder is marked notified
  (visible as a badge on the widget; logged server-side until
  `029_Notifications` provides a real delivery surface).
- As a user, I can mark a reminder complete, edit it inline, or delete
  it from the Dashboard.
- As an operator, restarting the backend never loses a reminder or
  double-fires one.

## Functional Requirements

1. `app/domain/reminders.py` — `Reminder` (id, title, description,
   remind_at, completed, fired_at, created_at, updated_at).
2. `app/domain/notifications.py` — `Notification`/`NotificationSink`
   (Protocol); `app/core/notifications/logging_sink.py`'s
   `LoggingNotificationSink` is the only implementation until `029`.
3. `app/repositories/reminder_repository.py` /
   `app/services/reminder_service.py` — CRUD, validation, and
   `pop_due_reminders()` (finds due/unfired/incomplete reminders, marks
   each fired before returning them).
4. `app/core/reminders/runtime.py`'s `ReminderRuntime` — registers the
   scheduler's first recurring job (`REMINDER_CHECK_INTERVAL_SECONDS`,
   default 30s), a due-check sweep, not one job per reminder (see the
   feature doc's "Why a recurring sweep").
5. `POST`/`GET`/`PATCH`/`DELETE /api/v1/reminders[/{id}]`.
6. `frontend-dashboard/src/components/dashboard/RemindersWidget.tsx` — a
   real Dashboard widget replacing the `PlaceholderWidget`.

## Non-functional Requirements

- Cross platform — SQLite/Alembic and APScheduler are both already
  proven on Raspberry Pi, Linux, Windows, and Docker.
- No paid subscriptions.
- Offline-first where practical — trivially true; no network involved.
- Fails soft: a notification-sink failure never crashes the scheduled
  sweep; the REST API never 500s on validation or a missing reminder.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: labelled inputs, a checkbox for completion, distinct
  `aria-label`s for the add-form vs. an in-place edit-form (avoiding an
  ambiguous duplicate-label collision once a row is being edited).

## Backend

- FastAPI: `app/api/v1/endpoints/reminders.py`.
- Clean Architecture: `app/domain/reminders.py` -> `app/services/
  reminder_service.py` -> `app/repositories/reminder_repository.py`.
- Service Layer: `ReminderService`.
- Repository Layer: `ReminderRepository`.
- Scheduler integration: `app/core/reminders/runtime.py`'s
  `ReminderRuntime` (infrastructure, outside the services/repositories
  layering, same tier as `app/core/voice`/`app/core/search`).

## Database

`reminders` table (third real table; first surrogate integer primary
key) — see
[03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md) for the
full schema. Migration: `backend/alembic/versions/0003_create_reminders_table.py`,
on top of `0002_create_context_facts_table`.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/reminders` | — | `{"reminders": [Reminder, ...]}` |
| `POST` | `/api/v1/reminders` | `{"title", "description"?, "remind_at"}` | `Reminder` (`201`) |
| `GET` | `/api/v1/reminders/{id}` | — | `Reminder` (`404` if missing) |
| `PATCH` | `/api/v1/reminders/{id}` | partial update | `Reminder` (`404` if missing) |
| `DELETE` | `/api/v1/reminders/{id}` | — | `204` (`404` if missing) |

## WebSocket Events

None — the Dashboard widget polls; see the feature doc's "Notification
delivery" for why (a stand-in for `029_Notifications`' eventual push
mechanism).

## Configuration

`REMINDER_CHECK_INTERVAL_SECONDS` (default 30.0) — env-only, not
DB-overridable; see the feature doc's Configuration section.

## Testing

- **Unit**: `tests/unit/test_reminder_repository.py`,
  `test_reminder_service.py`, `test_reminder_runtime.py` (including a
  real-scheduler-tick test, not just the sweep function called
  directly), `test_logging_notification_sink.py`. `test_migrations.py`
  extended for the `0003` revision. Frontend: `RemindersWidget.test.tsx`.
- **Integration**: `tests/integration/test_reminders_api.py` — full REST
  surface plus a real-app due-check-sweep proof.
- **E2E**: `tests/e2e/reminders.spec.ts` — the create-and-fire happy path
  against a real (sped-up for this test run) scheduler.

## Manual QA

See `docs/features/017_Reminders.md`'s own Manual QA checklist —
including a real backend process restart proving persistence — not
duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/017_Reminders.md`, Status:
Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new
backend module), documented, and verified against a running dev backend
across a real restart — see `docs/features/017_Reminders.md`'s own
Definition of Done for the complete file list and verification results.
