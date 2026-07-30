# 043 Logging

Status: **Done**

## Precondition check

The brief's own precondition: reuse `004 Backend Core`'s request-ID/
structured-logging middleware "if it exists" rather than building parallel
logging. It didn't fully exist — `app/core/logging.py` (present since
Project Setup) configures the root logger (console + a rotating file
handler) with a consistent `timestamp | level | logger | message` format,
but nothing tied a request to the log lines it produced, and nothing
logged each request/response automatically. `BACKLOG.md`'s own "004
Backend Core — remaining gaps" section tracked this exact item:

> Request-logging middleware — `core/logging.py` configures the logger
> itself, but nothing logs each request/response automatically.

This feature closes that gap by **extending** `core/logging.py` (a
request-id `ContextVar` + filter, configurable rotation, UTC timestamps)
and adding one new middleware on top of it
(`app/core/request_logging.py`), rather than building a second,
parallel logging path. Every pre-existing `logging.getLogger(__name__)`
call site in the app is unchanged — they all automatically pick up the
new request-id field and rotation policy for free, since they all flow
through the same root logger `configure_logging()` already owned.

## Scope

- Structured, centralized application logging — not just request
  logging. `configure_logging()` already centralizes every logger under
  one root configuration; this feature's job was to (a) tie request
  context into that existing structure and (b) make the file it writes
  to something an operator can actually see, review, and act on without
  SSHing into the box.
- Configurable log levels — the effective root logger level can be
  changed at runtime from the Admin Panel (`PATCH /api/v1/admin/logs/level`),
  no restart required.
- Log rotation appropriate for a Raspberry Pi's limited storage — see
  "Rotation policy" below.
- A way to view recent logs from the Admin Panel (`048_Admin_Panel`) —
  `GET /api/v1/admin/logs`, rendered as a new "Logs" section replacing
  that panel's own pre-existing extension-point placeholder.

## Non-goals

- **Live log streaming (WebSocket tail)**: the brief asks for "a way to
  view recent logs," not a live `tail -f`. A manual "Refresh" button in
  the Admin Panel is sufficient and matches the Backup & Restore
  section's own pull-based interaction model (`036_Backup_Restore`), not
  a push one. Revisit only if a real operational need for live tailing
  shows up.
- **Historical browsing across rotated backups**: `GET /api/v1/admin/logs`
  reads only the current `backend.log`, never `backend.log.1`/`.2`/`.3`.
  "View recent logs" doesn't require reconstructing history across
  rotation boundaries, and the current file alone already holds up to
  `log_max_bytes` (5MB default) of the most recent activity.
- **Persisting the runtime log-level override**: `PATCH
  /api/v1/admin/logs/level` changes the live process's root logger level
  immediately, but doesn't write it anywhere — it reverts to the
  `LOG_LEVEL` env default on restart. Deliberately in-memory/process-
  lifetime only, the same posture already established by
  `app/core/sessions.py`'s `InMemorySessionStore` and
  `app/core/rate_limit.py`'s `RateLimiter` — no new persistence
  mechanism, no DB coupling for an operational knob whose blast radius is
  "how noisy is stdout/the log file right now."
- **A general-purpose log-shipping/aggregation API**: the new admin
  endpoints are a debugging convenience for a self-hosted single
  instance, not a Loki/ELK-style ingestion surface.
- **Fully JSON-structured logging**: "structured" here means the
  existing consistent `timestamp | level | logger | request_id |
  message` text format (now request-id-aware), not a rewrite of every
  `logger.info(...)` call site across the codebase into structured
  key/value fields. That would be a much larger, more invasive change
  than this feature's own scope, and nothing in the brief asked for a
  JSON log sink.

## Architecture decision

**Extend `app/core/logging.py`, don't replace it.** Three additive
pieces, in order of how a request actually flows through them:

1. **`app/core/logging.py`** gained a module-level `request_id_var:
   ContextVar[str]` (default `"-"`) and a `_RequestIdFilter` attached to
   both the console and file handlers. `_LOG_FORMAT` changed from
   `"%(asctime)s | %(levelname)-8s | %(name)s | %(message)s"` to
   `"%(asctime)s | %(levelname)-8s | %(name)s | [%(request_id)s] |
   %(message)s"`. `configure_logging()` also now reads `log_max_bytes`/
   `log_backup_count` from `Settings` instead of hardcoded module
   constants, and sets `formatter.converter = time.gmtime` — log
   timestamps are now UTC, matching this app's more common DB-timestamp
   convention (reminders/notifications/users), rather than local time
   (unlike `018_Alarms`'s own deliberate use of local wall-clock time for
   recurrence evaluation — a log timestamp has no DST-adjacent reasoning
   behind it, so it follows the more common convention instead).
2. **`app/core/request_logging.py`** is new: `RequestLoggingMiddleware`
   (`BaseHTTPMiddleware`) generates a short id (`uuid4().hex[:12]`, never
   trusting an incoming header — the same "don't trust client-supplied
   values here" reasoning `_client_key`
   (`app/api/v1/endpoints/admin.py`) already applies to
   `X-Forwarded-For`) per request, sets `request_id_var` for the
   duration of that request, logs one `INFO` access-log line (method,
   path, status, duration) once the response is ready, and sets an
   `X-Request-ID` response header. Registered last in `main.py`'s
   middleware stack (outermost), so its duration measurement covers the
   full request — including CORS/GZip/security-header processing — and
   an exception raised anywhere still gets logged with a request id.
   Only wraps HTTP; `BaseHTTPMiddleware` already passes non-`http`
   scopes (the WebSocket routes) straight through, so no special-casing
   was needed for `014_Conversation_UI`'s/`029_Notifications`'s WS
   endpoints.
3. **`app/domain/logs.py`** + **`app/services/log_service.py`** are the
   new, small domain/service pair the Admin Panel's log viewer needed:
   `parse_log_lines()` (pure function, no I/O) turns the plain-text log
   format back into structured `LogEntry` records, treating any
   non-matching line (a `logger.exception()` traceback, which spans
   several raw lines) as a continuation of the previous entry's message
   rather than a malformed record — verified against real, messy
   traceback output during manual QA (see "Manual QA" below), not just
   synthetic test fixtures. `LogService` wraps file reading + parsing +
   level get/set; no DB table, no migration — the log file itself is the
   only store, exactly as it already was before this feature.

## Rotation policy

Unchanged defaults from what `core/logging.py` already shipped with
(5MB active file, 3 backups — capping total log storage at ~20MB), now
exposed as two tunable `Settings` fields (`log_max_bytes`,
`log_backup_count`, `Field(ge=..., le=...)`-bounded) instead of hardcoded
module constants — appropriate for a Raspberry Pi's limited SD-card
storage by being *bounded* regardless of request volume, not by logging
less. A busier deployment just rotates more often within the same total
cap; the cap itself, not the logging volume, is what protects the disk.

## Backend Design

- `app/core/config.py`: `log_max_bytes: int = Field(default=5*1024*1024,
  ge=102_400, le=104_857_600)`, `log_backup_count: int = Field(default=3,
  ge=0, le=20)`. Both env-only deployment knobs, same tier as
  `notification_history_limit`/`session_memory_max_turns` — not a
  per-user preference, so no DB-override mechanism was added for them.
- `app/core/logging.py`: `request_id_var`, `_RequestIdFilter`,
  `configure_logging()` (updated format, rotation from `Settings`, UTC
  converter).
- `app/core/request_logging.py`: `RequestLoggingMiddleware`.
- `app/domain/logs.py`: `VALID_LOG_LEVELS`, `InvalidLogLevel`,
  `validate_log_level()`, `LogEntry` (frozen dataclass — timestamp,
  level, logger_name, request_id, message), `parse_log_lines()`.
- `app/services/log_service.py`: `LogService(log_file_path)` —
  `get_recent_entries(limit=200, level=None)` (newest first — an
  operator glancing at this panel cares most about what just happened),
  `get_level()`, `set_level(level)`.
- `app/api/v1/endpoints/admin.py`: `GET /admin/logs` and `PATCH
  /admin/logs/level`, both behind the existing `require_admin_session`
  gate `048_Admin_Panel` already established for every other `/admin/*`
  route besides `/admin/auth/*` — no new auth mechanism.
- `app/main.py`: `configure_logging()` still runs first in `create_app()`
  (unchanged); `app.state.log_service` is constructed right after
  `app.state.backup_service` (always constructed — no "unconfigured"
  state, the log file always exists once logging is configured);
  `RequestLoggingMiddleware` is added last, after
  `SecurityHeadersMiddleware`.

## APIs

| Method | Path | Auth | Notes |
|---|---|---|---|
| `GET` | `/api/v1/admin/logs` | admin session | Query params: `limit` (default 200, 1–1000), `level` (optional, one of `DEBUG`/`INFO`/`WARNING`/`ERROR`/`CRITICAL`, 422 if invalid). Returns `{level, entries: [{timestamp, level, logger_name, request_id, message}]}`, newest first. |
| `PATCH` | `/api/v1/admin/logs/level` | admin session | Body `{level}`. Changes the running process's effective root-logger level immediately (not persisted — see "Non-goals"). Returns `{level}`. 422 for an invalid level. |

Every other endpoint's response now also carries an `X-Request-ID`
header (no auth required to see it — it's not sensitive, and it's what
lets a caller correlate a client-visible error with the matching backend
log line).

## WebSocket Events

None — this feature added no new WebSocket surface. See "Non-goals" for
why live log streaming (which would have needed one) was deliberately
out of scope.

## Configuration

| Setting | Env var | Default | Notes |
|---|---|---|---|
| Log level | `LOG_LEVEL` | `INFO` | Bootstrap-only (read before the DB is available, same tier as `DATABASE_URL`) — the *initial* level; runtime-adjustable afterward via the admin endpoint above. |
| Log directory | `LOG_DIR` | `logs` | Unchanged from before this feature. |
| Rotation size | `LOG_MAX_BYTES` | `5242880` (5MB) | New in this feature. |
| Rotation backup count | `LOG_BACKUP_COUNT` | `3` | New in this feature. |

## Frontend Design

- `frontend-dashboard/src/api/admin.ts`: `LogEntry`, `AdminLogsResponse`
  types, `fetchAdminLogs({level?, limit?})`, `updateAdminLogLevel(level)`
  — both via the existing `adminFetch` credentialed wrapper, no new auth
  plumbing.
- `frontend-dashboard/src/routes/AdminPage.tsx`: a new `LogsSection`
  replaces the panel's pre-existing "Logs" `ExtensionPointSection`
  placeholder (the "Users" placeholder is untouched — `037_User_Profiles`
  landed self-service-only, not cross-user admin management, so that
  extension point still has nothing behind it). Two independent
  `<select>` controls: **Log level** (the *effective* runtime level —
  changing it calls `PATCH /admin/logs/level` immediately) and **Filter**
  (a purely client-driven query of what's *displayed* from what's
  already been written — changing it re-fetches `GET /admin/logs` with a
  `level` query param), plus a **Refresh** button. Entries render as a
  scrollable, monospace list (timestamp, color-coded level, logger name,
  message with `whitespace-pre-wrap` so a multi-line traceback message
  displays correctly).
- `frontend-dashboard/src/i18n/translations.ts`: `admin.logs.*` keys
  replaced (the old `notYetAvailable` placeholder text is gone) with
  real ones (`description`, `levelLabel`, `levelUpdateError`,
  `filterLabel`, `filterAll`, `refresh`, `loadError`, `empty`) — English
  and Spanish, per this app's `032_Multilingual` convention.

## Testing

Backend (all new, `feature/043-logging`):

- `tests/unit/test_logs_domain.py` (13 tests) — `validate_log_level`
  (accepts every valid level, case/whitespace normalization, rejects
  unknown/empty), `parse_log_lines` (single line, multiple lines in file
  order, `request_id` `"-"` outside a request, **multi-line traceback
  lines correctly appended to the previous entry**, a non-matching line
  before any real entry is dropped not crashed on, blank lines ignored,
  empty content, levelname padding tolerance).
- `tests/unit/test_log_service.py` (13 tests) — missing file returns
  `[]`, newest-first ordering, `limit` caps correctly (from the *end* of
  the file, not the start), level filtering (incl. case normalization),
  invalid level raises, `get_level()`/`set_level()` incl. case
  normalization and invalid-level rejection.
- `tests/integration/test_admin_logs_api.py` (17 tests) — `GET
  /admin/logs`: 401 with no cookie, 401 when unconfigured, newest-first
  entries with a real session, response includes the current effective
  level, `limit`/`level` query params, 422 for an invalid level or
  out-of-bounds limit. `PATCH /admin/logs/level`: 401 without a session,
  changes the running process's level, 422 for an invalid level.
  Request-id middleware: every response carries `X-Request-ID`, two
  requests get different ids, **a request's own access-log line, read
  back through the real `LogService`, carries that same request id**.
- `tests/conftest.py`: a new autouse `_isolate_logging` fixture points
  `LOG_DIR` at a fresh `tempfile.mkdtemp()` per test — **a real
  test-isolation gap found and fixed, not hypothetical**: the first
  version of this fixture reused pytest's own per-test `tmp_path`
  fixture, which collided with `tests/integration/test_files_api.py`'s
  own use of `tmp_path` directly as its `FILE_MANAGER_ROOT` — that test
  asserts an *exact* directory listing, and the `logs/` directory
  `configure_logging()` creates inside a shared `tmp_path` silently
  appeared in it, breaking the assertion. Caught by running the full
  suite (`10 failed` where only 9 pre-existing voice-env failures were
  expected), diagnosed to the one genuinely new failure, and fixed by
  giving logging its own private tmp directory instead of sharing one
  with any other test's fixture — mirroring `036_Backup_Restore`'s own
  "found and fixed, not silently worked around" precedent for exactly
  this class of bug.

Backend suite after this feature: 1636 passed, 1 skipped, 9 pre-existing
voice-env failures unrelated to this feature (same baseline documented
by `037_User_Profiles`'s own testing section — whisper.cpp/sounddevice
event-loop teardown flakiness in a dev environment without the voice
extras' native audio backend, not something this feature touches).

Frontend (`feature/043-logging`):

- `frontend-dashboard/src/__tests__/unit/AdminPage.test.tsx`: a new
  `describe('logs')` block (6 tests) — empty state, renders real entries
  once loaded, load-failure error state, changing the log level calls
  `PATCH` and reflects the new value, update-failure error state,
  changing the filter re-fetches with the `level` query param. The
  shared `stubFetch` test helper gained realistic `/api/v1/admin/logs`
  and `/api/v1/admin/logs/level` branches (the previous generic fallback
  response, `{}`, crashed the new component — `entries.length` on
  `undefined` — the moment it was added; every pre-existing test in this
  file that renders the authenticated shell needed this fix, not just
  the new log tests).

Full frontend suite after this feature: 402 passed.

## Manual QA

Ran the real dev backend + dashboard (`preview_start`, ports 8000/5173)
and drove the Admin Panel's new Logs section through the browser tool
against the developer's own real, already-accumulated
`backend/logs/backend.log` (~19MB across `backend.log` +
`.log.1`/`.2`/`.3`, confirming the rotation policy's ~20MB total cap has
been holding in practice throughout this whole development session):

- Logged into the admin panel and confirmed the Logs section renders
  real entries — including a genuinely messy multi-line `ERROR`
  traceback (a pre-existing, unrelated `SECRET_ENCRYPTION_KEY` startup
  warning this dev environment already had) displaying as a single,
  correctly-grouped entry rather than being split across several bogus
  rows — the strongest possible confirmation that `parse_log_lines()`'s
  continuation-line handling works against real data, not just
  synthetic fixtures.
- Confirmed non-request log lines (APScheduler job runs, whisper.cpp
  model initialization) render correctly alongside request-driven
  `app.request` access-log lines.
- Changed the **Filter** select to `ERROR` and confirmed the list
  narrowed to only `ERROR` entries.
- Changed the **Log level** select to `DEBUG`; confirmed (via the
  backend's own request log, and a direct `GET
  /api/v1/admin/logs` call) that `PATCH /admin/logs/level` succeeded
  (`200`) and the running process's effective level actually changed —
  no restart needed.
- Confirmed every response in the live network log carried a unique
  `X-Request-ID` header and a matching one-line `app.request` access-log
  entry.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — pure stdlib
  (`logging`, `contextvars`, `uuid`), no new dependency.
- Dark/light theme — the new Logs section reuses the Admin Panel's
  existing `Card`/`Button`/`Text` components and Tailwind
  `dark:`-variant classes, no new styling surface.
- No paid services required.
- Independently testable — 43 new backend tests, 6 new frontend tests,
  none depending on any other unstarted feature.

## Definition of Done

- `make lint && make test` green (backend: Ruff/mypy/Black clean,
  1636 passed/1 skipped/9 pre-existing-unrelated-failed; frontend:
  ESLint/tsc/Vitest clean, 402 passed).
- This document's Status updated to Done.
- `CHANGELOG.md` updated.
- Conventional commits on `feature/043-logging`.
- No future feature implemented — live streaming, historical rotated-
  file browsing, and a persisted runtime log-level override were all
  identified and deliberately deferred (see "Non-goals").

## Sources

- `docs/features/043_Logging.md` (this document)
- `BACKLOG.md`'s "004 Backend Core — remaining gaps" (the item this
  feature resolves)
- `docs/architecture/04_API_GUIDELINES.md`'s new "Observability" section
- `docs/SDS/09_Operations/094_Logging.md`
