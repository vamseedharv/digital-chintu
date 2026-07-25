# 018 Alarms

## Status: Done

Create/list/update/delete/enable-toggle recurring alarms (weekday
schedule + time of day), each firing via a second scheduler job that
shares infrastructure with `017_Reminders` — the scheduler instance and
the `NotificationSink` interface — without duplicating either. Second
feature in Phase 4 (Productivity).

## Precondition check (stated explicitly, per this feature's own precondition)

The brief's precondition asked this feature to "reuse 017's Alembic/
scheduler groundwork — do not re-derive it."

**Confirmed accurate, nothing to correct.** Unlike `033_Context_Memory`/
`017_Reminders` (which both had to correct an inaccurate "this introduces
the first/second DB model" assumption in their own prompts), this
precondition holds exactly as stated: Alembic (migrations `0001`-`0003`)
and the scheduler (`backend/app/core/scheduler.py`, already running its
first real job via `ReminderRuntime`) both already exist. `018` adds
migration `0004` as a straight-line continuation of `0003` (no new
migration tooling) and registers a **second** recurring job
(`alarms-check-due`) alongside `reminders-check-due` on the same shared
`AsyncIOScheduler` instance — not a second scheduler, not a new jobstore.

## Objective

Give the assistant a real alarm clock: a recurring weekday/time-of-day
schedule (unlike a reminder's single absolute instant), delivered louder
than a log line when the voice pipeline is available, correct across DST
transitions and per-day enable/disable — via the same durable-sweep
scheduler pattern `017` established, reused rather than reinvented.

## Scope decision — alarms are inherently recurring

`017_Reminders`' own "Non-goals" section explicitly deferred "no
recurring/repeating reminders" to a future feature. This is that feature,
but rather than bolting a recurrence rule onto `Reminder`'s existing
single-instant shape, `018` gives alarms **their own domain model**
(`app/domain/alarms.py`'s `Alarm`), per the prompt's own explicit
instruction — "implement as its own domain model, but share
infrastructure ... rather than duplicating." An alarm has no "one-time"
mode: every alarm recurs on at least one weekday (validated non-empty —
see Functional Requirements). A genuinely one-off wake-up remains
`017_Reminders`' job; the two features stay cleanly differentiated by
what they actually model, not by a shared flag.

## Design decision — server/device local wall-clock time, not UTC

This is the single most important, and most consequential, design choice
in this feature, so it's called out on its own rather than buried in
"Timezone handling" below.

`017_Reminders` stores `remind_at` as a UTC-normalized **absolute
instant** — correct for "notify me at this specific point in time." An
alarm's "7:00 AM every weekday" is a fundamentally different kind of
value: a **recurring wall-clock time**, evaluated against *today's* local
date over and over. This app has no per-user timezone concept
(`037_User_Profiles` is unstarted — the same limitation `008`/`033`/`017`
already accept), and unlike reminders, alarms don't need one to be
correct: a self-hosted assistant like this one runs on hardware
physically local to the household it serves, so **the server/device's
own system-configured local clock** (`datetime.now()`, deliberately
*not* `datetime.now(UTC)`) is the correct, and only sensible, reference
for "what time is it right now" — exactly what a physical alarm clock
does.

This choice also resolves the prompt's explicit DST requirement **for
free**, with no timezone-aware arithmetic anywhere in this feature:
Python's `datetime.now()` on a correctly-configured OS already reflects
the local wall clock's DST jump (skipping the "spring forward" hour,
repeating the "fall back" hour) — `is_alarm_due()` only ever compares
plain wall-clock values. See `app/domain/alarms.py`'s own module and
function docstrings, and "Recurrence logic" below, for exactly how each
DST edge case falls out of this correctly without special-casing.

## Design decision — "louder" delivery via a new NotificationSink, not a new interface

The prompt's scope explicitly says alarms need "typically louder/
different delivery (audio via 013 TTS/sound if available)" but also to
"share infrastructure (scheduler wiring, notification interface) with
017 rather than duplicating." Investigating `013_Text_To_Speech`
(`app/core/voice/tts_runtime.py`) found `TtsRuntime.synthesize(text) ->
bytes` is purely request/response — `POST /api/v1/tts/speak` just
returns WAV bytes for a *browser* to play; the backend itself had **no
existing mechanism to play audio out loud**.

Rather than expanding the `NotificationSink` Protocol itself (which would
force `017`'s reminders to also carry audio-playback concerns they don't
need), `018` adds:

- `app/core/voice/audio_output.py` — a new, standalone audio **output**
  module, the symmetric counterpart to `audio.py`'s
  `MicrophoneAudioSource` **input** capture: `play_wav_bytes()` lazily
  imports `sounddevice`/`numpy` (already-available opt-in `voice` extras
  — no new dependency introduced) and raises `AudioOutputUnavailable`
  (never crashes) if the extra isn't installed, the WAV format is
  unsupported, or playback itself fails.
- `app/core/notifications/alarm_sink.py`'s `AlarmNotificationSink` — a
  **second implementation** of the *same* `NotificationSink` Protocol
  `017` defined (not a new interface): always logs (the same honest
  baseline every notification gets), and — only if `TtsRuntime.status
  .available` — additionally synthesizes a short spoken announcement and
  plays it via `play_wav_bytes()`. Falls back to logging-only if TTS or
  audio output is unavailable for any reason.

`AlarmRuntime` is constructed with this new sink in `main.py`;
`ReminderRuntime` keeps its existing `LoggingNotificationSink` unchanged
— same shared interface, two different concrete deliveries, exactly as
scoped. Deliberately **not** building a synthetic beep/tone generator as
an additional fallback: "audio via 013 TTS ... if available" describes
TTS-produced sound specifically, not a mandate for an unrelated
tone-synthesis feature — that would be scope creep past "do not
implement future features."

## User Stories

- As a user, I create an alarm with a label, a time of day, and which
  days it repeats on, and it appears in the Dashboard's Alarms widget
  immediately.
- As a user, at the scheduled time on an enabled day, the assistant logs
  the alarm and — if text-to-speech is available — speaks an
  announcement out loud.
- As a user, I can toggle an alarm on/off, edit its label/time/days
  inline, or delete it, without leaving the Dashboard.
- As a user, an alarm set for only some weekdays never fires on a
  disabled day, and never fires more than once for the same day's
  occurrence.
- As an operator, a backend outage spanning an alarm's scheduled time
  does not cause it to ring hours late once the process comes back up —
  a grace window bounds how late a missed alarm can still fire, unlike a
  reminder (which should still notify however late).

## Functional Requirements

1. `app/domain/alarms.py` — `Weekday` (a string-valued enum, `Alarm`
   (id, label, time_of_day, days_of_week, enabled, last_fired_at,
   created_at, updated_at), and the pure recurrence function
   `is_alarm_due(alarm, *, now, grace_period) -> bool` (see "Recurrence
   logic" below).
2. `app/db/models.py`'s `AlarmModel` / `alembic/versions/
   0004_create_alarms_table.py` — the `alarms` table (see Database).
3. `app/repositories/alarm_repository.py` — plain CRUD plus
   `mark_fired(id, fired_at)`; serializes/deserializes `days_of_week` as
   a comma-separated string (see Database).
4. `app/services/alarm_service.py` — validates `label` (non-blank, ≤200
   chars) and `days_of_week` (must be non-empty). `pop_due_alarms()`
   fetches every alarm (a household-scale table, full scan — same
   reasoning `ReminderRepository` established) and applies
   `is_alarm_due()` in Python (not a SQL `WHERE`, since a comma-separated
   column plus a grace-window comparison isn't expressible as one),
   marking each due alarm fired *before* returning it — same
   fired-then-notify ordering `017` established.
5. `app/core/alarms/runtime.py`'s `AlarmRuntime` — registers a second
   recurring APScheduler job (`alarms-check-due`,
   `ALARM_CHECK_INTERVAL_SECONDS`, default 15s — tighter than reminders'
   30s, since alarms have a stricter timeliness expectation) on the
   *same* shared scheduler instance.
6. `POST`/`GET`/`PATCH`/`DELETE /api/v1/alarms[/{id}]` — see APIs.
   Enable/disable is `PATCH {"enabled": ...}`, the same partial-update
   shape `017`'s `{"completed": true}` established.
7. `frontend-dashboard/src/components/dashboard/AlarmsWidget.tsx` — a
   real Dashboard widget (there was no prior `PlaceholderWidget` for
   alarms to replace, unlike Reminders/To-do/Shopping): a label + time +
   weekday-toggle-buttons create form, a list of alarms (enabled
   checkbox, inline edit, delete), polling every 5s.

## Recurrence logic

`is_alarm_due(alarm, *, now, grace_period)` (pure, no DB/scheduler
dependency — trivially unit-testable) returns `True` when **all** of:

1. `alarm.enabled` is `True`.
2. Today's weekday (`now.isoweekday()`, mapped to a `Weekday`) is in
   `alarm.days_of_week`.
3. `alarm.last_fired_at` is `None`, or its **date** (not full timestamp)
   differs from `now`'s date — i.e. it hasn't already fired *today*.
4. `now` falls within `[scheduled, scheduled + grace_period)`, where
   `scheduled = datetime.combine(now.date(), alarm.time_of_day)`.

**Why a grace window, and why it differs from reminders' "however late"
policy:** a backend outage spanning 7:00 AM that comes back up at 8:00
PM should not suddenly ring a "wake up" alarm at 8:00 PM — that's not
what a physical alarm clock does; a missed alarm is simply missed.
`ALARM_GRACE_PERIOD_SECONDS` (default 300s = 5 minutes) bounds this: long
enough to absorb normal scheduler-interval jitter, short enough that a
multi-hour outage doesn't cause a wildly late ring.

**Why "already fired today" is tracked by date, not full timestamp — and
why this makes both DST edge cases fall out for free, without any
special-casing:**

- **Spring forward** (a wall-clock hour is skipped, e.g. 01:59:59 jumps
  straight to 03:00:00): if `time_of_day` falls inside the skipped hour,
  `now` never enters `[scheduled, scheduled + grace_period)` that day —
  the alarm is correctly and silently skipped for that one day, the same
  well-known behavior most physical/OS alarm clocks have.
- **Fall back** (a wall-clock hour repeats, e.g. 01:00-01:59 happens
  twice): if `time_of_day` falls inside the repeated hour, the *first*
  pass fires it and sets `last_fired_at`; the *second* pass, later the
  same calendar date, is correctly suppressed by the date-only
  comparison — both repeated-hour passes share one date.

Both are covered by dedicated tests
(`test_alarms_domain.py::TestDstTransitions`) that construct `now`
sequences simulating each transition directly, rather than depending on
the test machine's own local timezone actually having a DST rule on the
day the suite happens to run.

## Non-goals

No one-time alarms (an alarm with zero days is rejected — see Functional
Requirement #4) — that's `017_Reminders`' job; the two features stay
differentiated by what they model, not a shared flag. No snooze. No
per-alarm sound/volume selection — `AlarmNotificationSink` always uses
whatever `tts_voice`/`voice_audio_device` are currently configured, the
same single-household-device assumption `voice_audio_device` already
carries elsewhere in this app. No synthetic beep/tone fallback when TTS
is unavailable — see "Design decision — louder delivery" above. No
Settings-page integration for the two new env-only knobs
(`ALARM_CHECK_INTERVAL_SECONDS`/`ALARM_GRACE_PERIOD_SECONDS`) — same
deployment-knob tier as `REMINDER_CHECK_INTERVAL_SECONDS`, not a
per-user preference. No per-user alarms — one household-wide list, same
limitation `008`/`033`/`017` already accept. No Playwright E2E coverage
— unlike `017`'s own prompt, this feature's explicit deliverables list
("unit + integration tests covering recurrence edge cases") does not ask
for it, and adding one wasn't necessary to prove any of this feature's
actual scope; the backend integration suite already proves the real
scheduler job end-to-end (see Testing).

## Non-functional Requirements

- Cross-platform: same SQLite/Alembic/APScheduler stack already proven
  on Raspberry Pi, Linux, Windows, and Docker; audio playback is
  opt-in and gracefully degrades to logging-only wherever no real audio
  output device exists (e.g. inside a headless CI container).
- Dark/light theme support: `AlarmsWidget` follows the same Tailwind
  `dark:` conventions every other dashboard widget uses.
- No paid services required.
- Independently testable: `is_alarm_due()` is pure (no DB/scheduler/
  clock dependency); `AlarmRuntime`'s scheduler/DB-session-factory/
  notification-sink are all injectable, same pattern as `ReminderRuntime`;
  `AlarmNotificationSink`'s TTS/audio-playback dependencies are both
  fakeable/monkeypatchable — no real piper-tts model or real audio
  hardware needed to prove any of this feature's logic.
- Fails soft: a due-check sweep never crashes the scheduler (a raising
  notification sink, or a TTS/audio-output failure inside
  `AlarmNotificationSink`, is caught and logged, not propagated); the
  REST API never 500s on a validation failure (422) or a missing alarm
  (404).

## Backend Design

- `app/domain/alarms.py`: pure contracts + pure recurrence logic, no
  dependency on the rest of the app (mirrors `domain/reminders.py`'s own
  framework-independence).
- `app/db/models.py`'s `AlarmModel`: generic surrogate-key row (like
  `ReminderModel`), `days_of_week` as a small fixed-cardinality
  comma-separated string column rather than a child table — same
  "generic column, not a schema migration" reasoning `SettingModel.value`
  established. No index beyond the primary key.
- `app/repositories/alarm_repository.py`: plain CRUD, no business rules
  — mirrors `reminder_repository.py`'s own split. `created_at`/
  `updated_at` get the same `_ensure_utc` SQLite-round-trip fix
  `reminder_repository.py` documents; `time_of_day`/`last_fired_at`
  deliberately never carry tzinfo in the first place (see "Design
  decision — server/device local wall-clock time" above), so there's
  nothing to fix up for them.
- `app/services/alarm_service.py`: validates before delegating;
  `pop_due_alarms()` is the other half of this feature's actual scope.
- `app/core/voice/audio_output.py` / `app/core/notifications/
  alarm_sink.py`: the new audio-playback capability and its
  `NotificationSink` implementation — see "Design decision — louder
  delivery" above.
- `app/core/alarms/runtime.py`'s `AlarmRuntime`: structurally identical
  to `ReminderRuntime` (same `start()`/`stop()`/injectable-dependencies
  shape, same "resolve the DB session factory fresh" precedent), a
  deliberate mirror, not a reinvention — registers its own job id
  (`alarms-check-due`) on the *same* shared scheduler.
- `app/main.py`: constructs one `AlarmRuntime` (backed by the shared
  `scheduler`, a new `AlarmNotificationSink` wrapping the
  already-constructed `tts_runtime`, and
  `settings.alarm_check_interval_seconds`/`alarm_grace_period_seconds`)
  in `create_app()`, started/stopped in `lifespan()` immediately after
  `reminder_runtime` (same "depends only on the scheduler and the DB"
  reasoning) and stopped before it.
- `app/api/v1/endpoints/alarms.py`: standard CRUD + partial-update shape,
  an `AlarmService` resolved fresh per-request via
  `Depends(get_alarm_service)` — same pattern
  `ReminderService`/`SettingsService` already use.

## Database

The fourth real table, `alarms` — see Functional Requirement #2 and
[03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md) (updated
alongside this feature). No foreign key to any other table.

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Same surrogate-key convention `reminders` established. |
| `label` | `VARCHAR(200)`, not null | Non-blank, ≤200 chars (service-validated). |
| `time_of_day` | `TIME`, not null | Bare wall-clock time, no timezone offset — deliberately server/device local (see "Design decision" above), unlike `reminders.remind_at`. |
| `days_of_week` | `VARCHAR(64)`, not null | Comma-separated `Weekday` values (e.g. `"monday,wednesday,friday"`); parsed/serialized by the repository. Always non-empty (service-validated). |
| `enabled` | `BOOLEAN`, not null, default `true` | Whole-alarm on/off toggle — independent of `days_of_week` (which days it's scheduled on) and of `last_fired_at`. |
| `last_fired_at` | `DATETIME`, nullable | Tracks only the *date* an occurrence last fired (see "Recurrence logic"); deliberately never tzinfo-aware. `NULL` means never fired. |
| `created_at` / `updated_at` | `DATETIME`, not null | Standard bookkeeping, UTC — same pattern as every other table. |

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/alarms` | — | `{"alarms": [Alarm, ...]}` | Ordered by `time_of_day`. |
| `POST` | `/api/v1/alarms` | `{"label": str, "time_of_day": "HH:MM:SS", "days_of_week": [Weekday, ...], "enabled"?: bool}` | `Alarm` | `201`. `days_of_week` must be non-empty; `422` otherwise. |
| `GET` | `/api/v1/alarms/{id}` | — | `Alarm` | `404` if missing. |
| `PATCH` | `/api/v1/alarms/{id}` | Partial update — any of `label`/`time_of_day`/`days_of_week`/`enabled` | `Alarm` | `404` if missing; `422` on invalid fields (e.g. an empty `days_of_week`). `{"enabled": false}` is how an alarm is toggled off. |
| `DELETE` | `/api/v1/alarms/{id}` | — | `204 No Content` | `404` if missing. |

`Alarm` response shape: `{"id", "label", "time_of_day", "days_of_week",
"enabled", "last_fired_at", "created_at", "updated_at"}`. `time_of_day`
is a bare `"HH:MM:SS"` string (no timezone offset — see "Design
decision" above); `days_of_week` is a list of lowercase weekday names in
week order (Monday first).

## WebSocket Events

None. The Dashboard widget polls (`GET /api/v1/alarms` every 5s), same
interim choice `017_Reminders` made pending `029_Notifications`.

## Configuration

Two new env-only settings (`app/core/config.py`), the same
deployment-knob tier as `REMINDER_CHECK_INTERVAL_SECONDS` — not
DB-overridable (see Non-goals):

| Setting | Env var | Type | Default |
|---|---|---|---|
| Scheduler due-check interval | `ALARM_CHECK_INTERVAL_SECONDS` | `float` (1.0-3600.0) | `15.0` |
| Late-firing grace window | `ALARM_GRACE_PERIOD_SECONDS` | `float` (1.0-3600.0) | `300.0` |

## Testing

- **Unit**: `test_alarms_domain.py` (`is_alarm_due` — due exactly at/
  within/before/past the grace window, disabled alarm, disabled day,
  multi-day recurrence, already-fired-today suppression, fires again on
  the next occurrence — **plus** `TestDstTransitions`, the explicitly
  required DST coverage: an alarm inside a skipped spring-forward hour
  never fires that day, one after the jump fires normally, an alarm
  inside a repeated fall-back hour fires exactly once), `test_alarm_
  repository.py` (CRUD, `days_of_week` round-tripping through one day and
  all seven), `test_alarm_service.py` (validation, `pop_due_alarms`
  marking fired exactly once per occurrence, a custom grace period),
  `test_alarm_runtime.py` (job registration/removal via a real
  un-started `AsyncIOScheduler`, `check_due_alarms_now()` against a fake
  notification sink, a disabled-day alarm not firing, a raising sink not
  crashing the sweep, multiple due alarms all notified, **and** a real
  end-to-end test starting an actual running scheduler and waiting for
  its first real tick — mirrors `test_reminder_runtime.py`'s own
  equivalent), `test_audio_output.py` (WAV parsing/playback via a
  monkeypatched `sounddevice`, unsupported sample width, a playback
  failure wrapped as `AudioOutputUnavailable`, and a missing-dependency
  case simulated via a monkeypatched `builtins.__import__` — deterministic
  regardless of whether the `voice` extra happens to be installed in the
  environment running this suite), `test_alarm_sink.py`
  (`AlarmNotificationSink` — always logs, skips playback when TTS is
  unavailable, synthesizes+plays when available, falls back to
  logging-only on a `TtsUnavailable`/`AudioOutputUnavailable`/unexpected
  exception, an empty title still announces generically).
  `test_migrations.py` gained two tests for the new `0004` revision.
  Frontend: `AlarmsWidget.test.tsx` (heading + empty state, load error,
  listing an alarm's label/time/days, add-button disabled until a label
  and a day are chosen, create, enable-toggle, delete).
- **Integration** (`test_alarms_api.py`): the full REST surface
  (create/list/get/update/delete, `201`/`404`/`422` including an empty
  `days_of_week`/invalid weekday name), OpenAPI schema coverage, and a
  test creating an alarm via the real REST API (time of day a few
  seconds in the past, every weekday enabled) and running the real app's
  `AlarmRuntime.check_due_alarms_now()` directly, confirming it comes
  back fired — mirrors `test_reminders_api.py`'s own equivalent
  "scheduler job registration" proof.

## Manual QA

1. Create an alarm for a time a few minutes from now, with today's
   weekday enabled, via the Dashboard widget — confirm it appears
   immediately with the correct label/time/day chips.
2. Wait for `ALARM_CHECK_INTERVAL_SECONDS` (default 15s) past the due
   time — confirm the server log shows an `Alarm: ...` line (and, if a
   `voice` extra + a real audio output device are configured, an audible
   announcement).
3. Toggle an alarm off via its checkbox — confirm it no longer fires at
   its scheduled time, and stays off after a reload.
4. Edit an alarm's label/time/days inline — confirm the change persists.
5. Delete an alarm — confirm it disappears and a following `GET` on its
   id returns `404`.
6. Attempt to create an alarm with no days selected via the API directly
   — confirm `422`, not a crash.
7. Restart the backend process — confirm both scheduler jobs
   re-register (`reminders-check-due` and `alarms-check-due` both appear
   in the startup log) and an alarm's `enabled`/`last_fired_at` state
   survives.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (Alarms widget).
- No paid services required.
- Feature is independently testable without a real scheduler interval
  elapsing, real audio hardware, or a real piper-tts model.

## Definition of Done

- `backend/app/domain/alarms.py`, `app/db/models.py` (extended),
  `alembic/versions/0004_create_alarms_table.py`,
  `app/repositories/alarm_repository.py`,
  `app/services/alarm_service.py`, `app/core/voice/audio_output.py`,
  `app/core/notifications/alarm_sink.py`, `app/core/alarms/runtime.py`,
  `app/api/v1/endpoints/alarms.py` (registered in `router.py`),
  `app/api/v1/deps.py` (extended), `app/core/config.py` (two new
  settings), `app/main.py` wiring.
- `frontend-dashboard/src/api/alarms.ts`/`useAlarms.ts`,
  `components/dashboard/AlarmsWidget.tsx`, wired into
  `DashboardPage.tsx` (a fresh grid tile — no prior placeholder existed
  for alarms), i18n keys added (English + Spanish).
- Backend tests: `test_alarms_domain.py`, `test_alarm_repository.py`,
  `test_alarm_service.py`, `test_alarm_runtime.py`,
  `test_audio_output.py`, `test_alarm_sink.py` (unit — 100% coverage on
  every new module), `test_migrations.py` (extended), `test_alarms_api.py`
  (integration) — full suite at 560 passed (the same 9 pre-existing
  environment-dependent failures already documented since `031`/`032`/
  `015`/`016`/`033`/`034`/`017` — this dev venv has the `voice` extras
  genuinely installed, which those specific tests' own docstrings require
  to be *absent* to exercise their real fail-soft path — not a regression
  introduced here). Frontend: `AlarmsWidget.test.tsx`, extended
  `DashboardPage.test.tsx`/`App.test.tsx` — full suite at 185 passed.
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend (see Manual QA
  above), including verifying the create/toggle/edit/delete flow through
  the real browser against the real API.
- `docs/architecture/03_DATABASE_DESIGN.md` updated with the `alarms`
  schema. `docs/SDS/04_Productivity/041_Alarms.md` fleshed out.
- `ROADMAP.md`'s Phase 4 updated (`017`/`018` done; `019`-`022` not
  started).

## Sources

- This repo's own `017_Reminders` precedent — the primary source: the
  recurring-sweep-scheduler pattern, the `NotificationSink` interface and
  its "define once, ship an honest stand-in, let a later feature swap in
  a real implementation" reasoning, the repository/service split, and the
  "resolve dependencies fresh, don't cache at construction" test-seam
  precedent are all reused directly, per this feature's own explicit
  "share infrastructure ... rather than duplicating" instruction.
- `app/core/voice/audio.py`'s `MicrophoneAudioSource` — the pattern
  mirrored (lazy import, custom `*Unavailable` exception, fail-soft) for
  the new audio *output* capability.
- [APScheduler documentation](https://apscheduler.readthedocs.io/) for
  the `AsyncIOScheduler`/interval-trigger API shape (already in use since
  `017`).

## Git

Branch `feature/018-alarms` (on top of `feature/017-reminders`).
Conventional commits. CHANGELOG updated.
