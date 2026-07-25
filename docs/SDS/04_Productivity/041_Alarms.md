# 041 Alarms

Status: **implemented** — see
[docs/features/018_Alarms.md](../../features/018_Alarms.md) for the full
design rationale (the precondition check, the "server/device local
wall-clock time, not UTC" decision and how it resolves DST for free, the
new audio-output/`AlarmNotificationSink` delivery mechanism). This
document is the domain-area reference; the feature doc is the
authoritative "why."

## Purpose

A recurring alarm clock — weekday/time-of-day schedule, louder-than-a-
log-line delivery when text-to-speech is available — reusing `017
_Reminders`' scheduler and notification infrastructure rather than
duplicating it.

## Context

Builds on the recurring-sweep-scheduler pattern `017_Reminders`
established (`backend/app/core/scheduler.py`) and the `NotificationSink`
interface it defined — `alarms` is the fourth real table, on the same
Alembic chain, not a new persistence mechanism (see the feature doc's
"Precondition check"). Unlike a reminder's single absolute UTC instant,
an alarm's "time of day" is deliberately server/device local wall-clock
time (see the feature doc's own design-decision section) — the one
genuinely new domain concept this feature introduces.

## User Stories

- As a user, I create an alarm with a label, a time, and which days it
  repeats on, and it appears on the Dashboard immediately.
- As a user, at the scheduled time on an enabled day, the alarm fires —
  logged server-side, and spoken out loud if text-to-speech is available.
- As a user, I can toggle an alarm on/off, edit it inline, or delete it
  from the Dashboard.
- As an operator, a disabled day never fires, an alarm never double-fires
  for the same day's occurrence, and a backend outage spanning the
  scheduled time doesn't cause a wildly late ring once the process
  restarts.

## Functional Requirements

1. `app/domain/alarms.py` — `Weekday`, `Alarm` (id, label, time_of_day,
   days_of_week, enabled, last_fired_at, created_at, updated_at), and the
   pure `is_alarm_due()` recurrence function.
2. `app/repositories/alarm_repository.py` / `app/services/alarm_service.py`
   — CRUD, validation (non-blank label, non-empty `days_of_week`), and
   `pop_due_alarms()` (applies `is_alarm_due()` to every stored alarm,
   marks each due one fired before returning it).
3. `app/core/voice/audio_output.py` / `app/core/notifications/
   alarm_sink.py`'s `AlarmNotificationSink` — a second `NotificationSink`
   implementation: always logs, additionally speaks via `013`'s
   `TtsRuntime` + real local audio playback when available.
4. `app/core/alarms/runtime.py`'s `AlarmRuntime` — registers a second
   recurring scheduler job (`ALARM_CHECK_INTERVAL_SECONDS`, default 15s)
   on the same shared scheduler instance `017` already started.
5. `POST`/`GET`/`PATCH`/`DELETE /api/v1/alarms[/{id}]`.
6. `frontend-dashboard/src/components/dashboard/AlarmsWidget.tsx` — a
   real Dashboard widget (a fresh grid tile; no prior placeholder
   existed for alarms).

## Non-functional Requirements

- Cross platform — same SQLite/Alembic/APScheduler stack already proven
  on Raspberry Pi, Linux, Windows, and Docker; audio playback degrades
  to logging-only wherever no real output device exists.
- No paid subscriptions.
- Offline-first where practical — trivially true; no network involved.
- Fails soft: a notification-sink failure (including a TTS/audio-output
  failure) never crashes the scheduled sweep; the REST API never 500s on
  validation or a missing alarm.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget; weekday
  toggles wrap on narrow viewports.
- Accessibility: labelled inputs, a `role="group"` weekday toggle row
  with per-day `aria-pressed`/`aria-label`s, a checkbox for the
  enabled/disabled toggle, distinct `aria-label`s for the add-form vs.
  an in-place edit-form.

## Backend

- FastAPI: `app/api/v1/endpoints/alarms.py`.
- Clean Architecture: `app/domain/alarms.py` -> `app/services/
  alarm_service.py` -> `app/repositories/alarm_repository.py`.
- Service Layer: `AlarmService`.
- Repository Layer: `AlarmRepository`.
- Scheduler integration: `app/core/alarms/runtime.py`'s `AlarmRuntime`
  (infrastructure, outside the services/repositories layering, same tier
  as `app/core/reminders`/`app/core/voice`).

## Database

`alarms` table (fourth real table) — see
[03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md) for the
full schema. Migration: `backend/alembic/versions/0004_create_alarms_table.py`,
on top of `0003_create_reminders_table`.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/alarms` | — | `{"alarms": [Alarm, ...]}` |
| `POST` | `/api/v1/alarms` | `{"label", "time_of_day", "days_of_week", "enabled"?}` | `Alarm` (`201`) |
| `GET` | `/api/v1/alarms/{id}` | — | `Alarm` (`404` if missing) |
| `PATCH` | `/api/v1/alarms/{id}` | partial update | `Alarm` (`404` if missing) |
| `DELETE` | `/api/v1/alarms/{id}` | — | `204` (`404` if missing) |

## WebSocket Events

None — the Dashboard widget polls, same interim choice `017_Reminders`
made pending `029_Notifications`.

## Configuration

`ALARM_CHECK_INTERVAL_SECONDS` (default 15.0), `ALARM_GRACE_PERIOD_SECONDS`
(default 300.0) — both env-only, not DB-overridable; see the feature
doc's Configuration section.

## Testing

- **Unit**: `tests/unit/test_alarms_domain.py` (recurrence logic
  including dedicated DST-transition tests), `test_alarm_repository.py`,
  `test_alarm_service.py`, `test_alarm_runtime.py` (including a
  real-scheduler-tick test), `test_audio_output.py`, `test_alarm_sink.py`.
  `test_migrations.py` extended for the `0004` revision. Frontend:
  `AlarmsWidget.test.tsx`.
- **Integration**: `tests/integration/test_alarms_api.py` — full REST
  surface plus a real-app due-check-sweep proof.
- **E2E**: none — see the feature doc's Non-goals for why this wasn't
  part of this feature's explicit scope.

## Manual QA

See `docs/features/018_Alarms.md`'s own Manual QA checklist — including
a real backend process restart proving both scheduler jobs re-register —
not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/018_Alarms.md`, Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new
backend module), documented, and verified against a running dev backend
— see `docs/features/018_Alarms.md`'s own Definition of Done for the
complete file list and verification results.
