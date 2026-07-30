# 094 Logging

Status: **implemented** — see
[docs/features/043_Logging.md](../../features/043_Logging.md) for the
full "why" writeup. This document is the domain-area reference; the
feature doc is the authoritative source.

## Purpose

Structured, centralized application logging with a request-ID thread
running through it, a size-bounded rotation policy appropriate for a
Raspberry Pi's limited storage, and a way for an operator to view recent
activity and adjust the running process's log level — all from the
existing Admin Panel, no SSH access required.

## Context

`app/core/logging.py` has configured the root logger (console + rotating
file) since Project Setup, but nothing tied a request to the log lines it
produced, and nothing logged each request/response automatically —
tracked as a known gap in `BACKLOG.md`'s "004 Backend Core — remaining
gaps" since that section was first written. This feature closes it by
extending that existing module rather than building a parallel logging
path, and gives the Admin Panel (`048_Admin_Panel`) a real "Logs" section
in place of its own pre-existing extension-point placeholder.

## User Stories

- As a self-hoster debugging a problem, I can open the Admin Panel and
  see recent backend activity without SSHing into the device or Docker
  host to `tail` a file.
- As a self-hoster chasing down one specific failed request, I can match
  the `X-Request-ID` header on a client-visible error to the exact log
  lines that request produced across every module involved in handling
  it.
- As a self-hoster who needs more detail temporarily, I can bump the log
  level to `DEBUG` from the Admin Panel without restarting the backend,
  and put it back afterward the same way.

## Functional Requirements

See `043_Logging.md`'s own "Scope"/"Backend Design"/"APIs" sections for
the full specification.

## Non-functional Requirements

- Cross platform: pure stdlib (`logging`, `contextvars`, `uuid`,
  `logging.handlers.RotatingFileHandler`) — no new dependency, works
  identically on Raspberry Pi, Linux, Windows, Docker.
- No paid subscriptions: purely local file-based logging, no external
  log-shipping service.
- Bounded storage: rotation policy caps total log disk use (~20MB by
  default: 5MB active file × 4 total files) regardless of request
  volume — the cap protects the disk, not reduced logging under load.

## UI

- Dark mode / light mode: inherited from the Admin Panel's existing
  `Card`/`Button`/`Text` components, no new styling surface.
- Glassmorphism: unchanged — reuses the admin panel's existing visual
  language.
- Responsive: the section is a `sm:col-span-2` `Card` (wider than its
  siblings, to fit the log entry list) in the admin panel's existing
  responsive grid.
- Accessibility: both `<select>` controls have visible, associated
  `<label>` text (`Log level`, `Filter`); errors surfaced via
  `role="alert"` text, matching the rest of the admin panel.

## Backend

- FastAPI: `GET /admin/logs`, `PATCH /admin/logs/level` in
  `app/api/v1/endpoints/admin.py`, gated by the existing
  `require_admin_session` dependency — no new auth mechanism.
- Clean Architecture: `app/domain/logs.py` (pure domain — `LogEntry`,
  log-level validation, the plain-text log format parser) →
  `app/services/log_service.py` (the only service layer involved — no
  repository, since this feature reads the log file directly rather
  than going through the ORM).
- Service Layer: `LogService` is the sole owner of file-reading/parsing
  and runtime level get/set; the endpoint layer only translates outcomes
  to HTTP responses.
- Repository Layer: not used by this feature — see above.
- Cross-cutting: `app/core/logging.py` (request-id `ContextVar` + log
  filter, UTC timestamps, configurable rotation) and
  `app/core/request_logging.py` (the new `RequestLoggingMiddleware`)
  apply to every request in the app, not just this feature's own
  endpoints.

## Database

No new table, no migration. The rotating log file itself is the only
store; the runtime log-level override is in-memory/process-lifetime
only, not persisted — see `043_Logging.md`'s "Non-goals" for why.

## APIs

See `043_Logging.md`'s "APIs" section for the full request/response
contract of both endpoints, and its new "Observability" section in
`docs/architecture/04_API_GUIDELINES.md` for the `X-Request-ID` header
convention that now applies to every endpoint in the app, not just
these two.

## WebSocket Events

None — see `043_Logging.md`'s "Non-goals" for why live log streaming was
deliberately out of scope.

## Configuration

`LOG_LEVEL`, `LOG_DIR` (both pre-existing), `LOG_MAX_BYTES`,
`LOG_BACKUP_COUNT` (both new in this feature) — see `043_Logging.md`'s
"Configuration" table.

## Test Plan

See `043_Logging.md`'s "Testing" section for the full breakdown (13 +
13 = 26 backend unit tests, 17 backend integration tests, 6 new frontend
tests, plus a real test-isolation gap found and fixed in
`tests/conftest.py`).

## Manual QA

See `043_Logging.md`'s "Manual QA" section — verified against the real
dev backend's own already-accumulated, multi-file rotated log, including
a genuine multi-line traceback parsed correctly.

## Claude Code Prompt

See the original brief quoted in `043_Logging.md`'s Git history
(`feature/043-logging`).

## Definition of Done

See `043_Logging.md`'s "Definition of Done".
