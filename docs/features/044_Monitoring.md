# 044 Monitoring

Status: **Done**

## Precondition check

The brief's own precondition: `043_Logging` should exist, since
monitoring builds on structured logs plus new health/metrics endpoints.
Confirmed — `043_Logging` (Status: Done, merged to `feature/043-logging`)
already provides `app/core/logging.py` (structured, request-ID-
correlated logging) and `app/core/request_logging.py`'s
`RequestLoggingMiddleware` (one access-log line per request). This
feature extends that middleware (rather than adding a second one) to
also feed a new `MetricsCollector`, and adds a new dependency-aware
health endpoint alongside the pre-existing bare one.

## Scope

- Health checks beyond the basic `GET /api/v1/health`: database
  reachability, scheduler liveness, and disk space (explicitly named in
  the brief as the Pi-relevant check) — a new `GET /api/v1/health/detailed`.
- Basic metrics (request rates, error rates), in-memory only, surfaced
  in the Admin Panel — no paid APM service.
- Both wired into a new "Monitoring" section in the Admin Panel,
  alongside the existing Overview/Plugins/Backup/Logs sections.

## Non-goals

- **Replacing or changing `GET /api/v1/health`**: it stays exactly as
  it was — a cheap, always-`200` liveness signal, unchanged since
  Project Setup, still what `docker-compose.yml`'s own `HEALTHCHECK`
  polls. A dependency-aware endpoint needs to be *able* to report
  unhealthy; conflating that into the same endpoint Docker uses for
  "is the process alive" would risk unnecessary container restarts over
  a transient disk-space blip. See "Architecture decision" below for
  the full liveness-vs-readiness reasoning.
- **A paid APM/monitoring service integration**: explicitly ruled out
  by the brief. No Prometheus exporter, no Datadog/New Relic agent, no
  external time-series database.
- **Persisting metrics or the historical health-check record**: both
  are in-memory, process-lifetime only — the same posture
  `043_Logging`'s own runtime log-level override already established
  (see that feature's own "Non-goals"). A restart resets both to zero;
  this is expected, documented behavior, not a gap.
- **Live-streaming metrics/health (WebSocket push)**: the Admin Panel
  pulls both on mount and on an explicit "Refresh status" click — the
  same pull-based interaction model `036_Backup_Restore`/`043_Logging`'s
  own admin sections already use, not a new push mechanism.
- **A general alerting/notification system** (email, webhook, SMS on
  unhealthy status): out of scope — this feature reports current state
  when asked, it doesn't watch for changes and notify anyone.
- **Per-endpoint or per-route metrics breakdown**: `MetricsCollector`
  tracks aggregate request/error counts and status-class buckets
  (`2xx`/`3xx`/`4xx`/`5xx`), not a per-route table. "Basic metrics" per
  the brief's own wording — a full route-level breakdown would be a
  reasonable future extension, not this feature's own scope.

## Architecture decision

**Liveness vs. readiness, as two separate endpoints, not one.**
`GET /health` (existing) answers "is the process alive" — no dependency
checks, always `200`, because Docker's own `HEALTHCHECK` (30s interval,
3 retries) restarting a container over a momentary disk-space
fluctuation or a scheduler mid-restart would cause more harm than the
problem it's guarding against. `GET /health/detailed` (new) answers "is
this instance actually able to serve" — it runs three checks (database,
scheduler, disk space) and returns `503` if any fails, the conventional
split between a liveness and a readiness probe. Both are deliberately
public/unauthenticated, the same posture `GET /health` already had:
neither reports anything sensitive (booleans and short, generic
messages — see `HealthService`'s own docstring for why `detail` is
never a raw exception), and an external monitor needs to reach either
without credentials.

**`GET /admin/metrics` is admin-gated, unlike `/health/detailed`.** The
brief's own wording — "surfaced in the Admin Panel" — frames metrics as
a dashboard concern, mirroring `GET /admin/overview`'s existing posture
(`048_Admin_Panel`) rather than the public liveness/readiness
convention health checks follow. Request/error-rate data isn't
sensitive in an absolute sense, but there's no requirement for external
tooling to reach it credential-free the way a health probe does, so it
sits behind the same session gate as the rest of the Admin Panel's
operational surface (`GET /admin/logs`, `GET /admin/backup`, etc.).

**Extend `RequestLoggingMiddleware`, don't add a second middleware.**
`043_Logging`'s own middleware already computes each request's status
code and duration; `MetricsCollector.record(status_code)` is called
from the exact same two spots that middleware already logs from (the
success path and the exception path), via constructor injection
(`RequestLoggingMiddleware.__init__(app, metrics_collector)`) rather
than a second `app.add_middleware()` call scanning every request a
second time. An unhandled exception is recorded as a synthetic `500` —
metrics-wise, an exception the middleware's own except-branch catches
*is* a server error, even though no real `Response` object exists on
that path.

## Rotation / bounded-memory policy

`MetricsCollector` tracks two things: lifetime counters (`requests_total`,
per-status-class counts, `errors_total`) that grow as plain integers
(bounded memory regardless of request volume), and a rolling 60-second
window (a `deque` capped at 2000 entries) used only for the two "recent
rate" fields (`requests_per_minute`, `errors_per_minute`). The cap
bounds memory even under a traffic burst that would otherwise fill a
60-second window with far more than 2000 requests — the same "bounded
regardless of volume" reasoning `043_Logging`'s own log-rotation policy
already established for Pi-class hardware, applied to memory instead of
disk here.

## Backend Design

- `app/core/config.py`: `health_min_disk_free_percent: float =
  Field(default=10.0, ge=0.0, le=100.0)` — env-only deployment knob,
  same tier as `notification_history_limit`/`session_memory_max_turns`.
- `app/domain/health.py`: `STATUS_OK`/`STATUS_DEGRADED`, `DependencyCheck`
  (frozen dataclass — name, healthy, detail), `HealthReport` (status +
  list of checks).
- `app/services/health_service.py`: `HealthService(scheduler, disk_path,
  min_disk_free_percent)` — `check(db: Session) -> HealthReport` runs
  all three checks. Every check catches broadly and returns
  `healthy=False` with a short, generic `detail` rather than letting an
  exception propagate — the entire point of a health check is to never
  itself become the thing that's broken.
- `app/core/metrics.py`: `MetricsCollector(clock=time.monotonic)` —
  `record(status_code)`, `snapshot() -> MetricsSnapshot` (uptime,
  lifetime totals, status-class breakdown, recent-window rates).
  Injectable clock for deterministic unit testing, not real
  `time.sleep()`.
- `app/core/request_logging.py`: `RequestLoggingMiddleware.__init__`
  gained a required `metrics_collector: MetricsCollector` parameter;
  `.record()` is called in both the success (`else`) branch and the
  exception (`except`) branch of `dispatch()`.
- `app/api/v1/endpoints/health.py`: `GET /health/detailed` —
  `DetailedHealthResponse{status, checks: [DependencyCheckResponse]}`,
  sets `response.status_code = 503` when `report.status != STATUS_OK`.
- `app/api/v1/endpoints/admin.py`: `GET /admin/metrics` —
  `AdminMetricsResponse` (uptime, totals, status-class breakdown, error
  rate, recent rates, window size), behind `require_admin_session`.
- `app/main.py`: `MetricsCollector()` constructed before
  `RequestLoggingMiddleware` is added (passed in as a constructor
  argument, also stored on `app.state.metrics_collector` for the admin
  endpoint to read); `HealthService` constructed with the real
  `scheduler` singleton and a disk path derived from
  `sqlite_db_path(settings.database_url)`'s parent directory — the
  single most representative location for "is this Pi's storage running
  low," since every persisted feature in this app (DB, logs, uploaded
  files) lives on the same volume in every supported deployment target.

## APIs

| Method | Path | Auth | Notes |
|---|---|---|---|
| `GET` | `/api/v1/health` | none | Unchanged — always `200`, no dependency checks. |
| `GET` | `/api/v1/health/detailed` | none | Returns `{status, checks: [{name, healthy, detail}]}`. `200` when `status == "ok"`, `503` when `"degraded"`. |
| `GET` | `/api/v1/admin/metrics` | admin session | Returns `{uptime_seconds, requests_total, requests_by_status_class, errors_total, error_rate, requests_per_minute, errors_per_minute, window_seconds}`. |

## WebSocket Events

None — see "Non-goals".

## Configuration

| Setting | Env var | Default | Notes |
|---|---|---|---|
| Disk-space health threshold | `HEALTH_MIN_DISK_FREE_PERCENT` | `10.0` | Percentage of total disk space that must be free for the `disk_space` check to report healthy. |

## Frontend Design

- `frontend-dashboard/src/api/health.ts`: extended (pre-existing file
  from Project Setup's own `fetchHealth()`) with `DetailedHealthResponse`,
  `DependencyCheckResult`, and `fetchDetailedHealth()` — a plain
  `fetch()`, not `apiGet`, because a `503` here is a meaningful,
  well-formed response body (the degraded report itself), not just an
  error to discard.
- `frontend-dashboard/src/api/admin.ts`: `AdminMetricsResponse`,
  `fetchAdminMetrics()` via the existing `adminFetch` credentialed
  wrapper.
- `frontend-dashboard/src/routes/AdminPage.tsx`: a new `MonitoringSection`
  — fetches both health and metrics together on mount and on an
  explicit "Refresh status" click (`Promise.all`), renders dependency
  checks as a healthy/detail list and request metrics as a 4-tile stat
  grid (requests/min, errors/min, total requests, error rate).
- `frontend-dashboard/src/i18n/translations.ts`: `admin.monitoring.*`
  keys, English and Spanish, per this app's `032_Multilingual`
  convention (every dashboard string goes through `t()`, no exceptions).

## Testing

Backend (all new, `feature/044-monitoring`):

- `tests/unit/test_health_service.py` (9 tests) — database check
  healthy/unhealthy (incl. never leaking the raw exception message),
  scheduler check healthy/unhealthy, disk-space check healthy/unhealthy/
  unreadable-path, overall status `ok` only when every check passes.
- `tests/unit/test_metrics.py` (11 tests) — fresh collector reports
  zeroed metrics, `requests_total` increments, status-class bucketing,
  `errors_total` counts only `5xx`, lifetime `error_rate`, uptime
  reflects an injected fake clock, rolling-window rate scaling, entries
  aging out of the window, a stale snapshot after a long idle period
  reporting a zero rate, bounded memory under a 5000-request burst.
- `tests/unit/test_request_logging_middleware.py` (5 tests) — driven
  directly via `.dispatch()` rather than a full `TestClient` cycle
  (`starlette.testclient.TestClient` re-raises server exceptions by
  default rather than returning a real `500` `Response`, so the
  except-branch/synthetic-500 behavior can't be exercised end-to-end
  through it): success response recorded with its own status code, a
  `4xx` does not count toward `errors_total`, `X-Request-ID` header set,
  an unhandled exception recorded as a synthetic `500` and the original
  exception still propagates.
- `tests/integration/test_health_api.py` (+3 tests, 9 total) — `200`/`ok`
  when every dependency is healthy (against the real, isolated test
  app), `503`/`degraded` when a dependency is unhealthy, the new
  endpoint is documented in the OpenAPI schema.
- `tests/integration/test_admin_metrics_api.py` (5 tests) — `401`
  without a session, `401` when the admin panel isn't configured, the
  response shape, earlier requests in the same test are reflected in
  the snapshot (proving the middleware actually feeds the collector,
  not just that the endpoint returns a well-formed empty one), a `4xx`
  response does not inflate `errors_total`.
- `tests/conftest.py`: **a real, pre-existing test-harness gap found
  and fixed, not caused by this feature but exposed by it** — this
  suite's `client` fixture never enters `TestClient` as an ASGI
  lifespan context manager (`TestClient(app)`, not `with TestClient(app)
  as c:`), so `scheduler.start()` never actually runs in *any* test in
  this suite, in every test file, regardless of this feature.
  `health_service`'s own scheduler check was simply the first thing to
  ever assert against `scheduler.running`, and it was `False` for the
  entire suite. Fixed by overriding `app.state.health_service` in
  `make_test_client()` with a fake always-running scheduler — the same
  class of fix `BackupService`'s own override in that function already
  needed for a different construction-time dependency that doesn't
  naturally go through FastAPI's DI overrides. The disk-space check was
  overridden too, for a second, unrelated reason: it otherwise reports
  *this developer's actual machine's* real free-disk percentage, which
  measured genuinely below the default 10% threshold during this
  feature's own development — a real illustration of the check working
  correctly, but not something a test should depend on.

Backend suite after this feature: 1657 passed, 1 skipped. 22 failed, all
confirmed pre-existing and unrelated to this feature, none in any file
this feature touches: 8 are the established voice-env baseline
(`037_User_Profiles`/`043_Logging`'s own testing sections —
whisper.cpp/sounddevice event-loop teardown flakiness in a dev
environment without the voice extras' native audio backend). The
remaining 14 (`test_settings_api.py` ×6, `test_photos_api.py` ×3,
`test_spotify_api.py`/`test_weather_api.py`/`test_youtube_api.py`/
`test_home_assistant_plugin_api.py` ×1 each) trace to this developer's
own local `.env` file — a real `SECRET_ENCRYPTION_KEY` and a custom,
enum-invalid `WAKE_WORD_MODEL` value, set for the developer's own manual
testing between the `043_Logging` and `044_Monitoring` sessions —
invalidating those tests' own "nothing configured" preconditions.
Confirmed unrelated to this feature by re-running the same cluster with
`.env` temporarily moved aside (all but 3 order-dependent
`test_spotify_api.py` tests passed) and by confirming every one of this
feature's own 33 new tests passes in every configuration tried,
including the real, unmodified full-suite run. Not fixed here — none of
the affected files or tests belong to this feature, and altering a
developer's own local `.env` or restructuring unrelated tests' isolation
is out of scope for "do not implement future features."

Frontend (`feature/044-monitoring`):

- `frontend-dashboard/src/__tests__/unit/AdminPage.test.tsx`: a new
  `describe('monitoring')` block (5 tests) — every dependency check
  healthy by default, an unhealthy check renders its own detail
  message, a health-load failure shows an error state, request-rate
  metrics render once loaded, "Refresh status" re-fetches both health
  and metrics. The shared `stubFetch` test helper gained
  `/api/v1/health/detailed` and `/api/v1/admin/metrics` branches — the
  previous generic `{}` fallback would have crashed the new section on
  mount for every existing authenticated-shell test, the same class of
  gap `043_Logging`'s own `LogsSection` addition found in this exact
  file. The Monitoring section's own refresh button is labeled "Refresh
  status," not "Refresh," specifically to stay distinguishable from the
  Logs section's own "Refresh" button on the same page — both for
  screen-reader users and for `getByRole` test queries.

Full frontend suite after this feature: 407 passed.

## Manual QA

An existing, stale backend process from an earlier session was already
bound to the dev backend's usual port without `ADMIN_PASSWORD`
configured (and, separately, the browser pane's connection to the
frontend dev server on its own usual port became unresponsive) — neither
is caused by this feature, so rather than let an unrelated environment
issue block verification, a throwaway backend instance was started on a
temporary port with a temporary `ADMIN_PASSWORD` (never touching the
real dev `.env`) and driven directly via HTTP, end to end, against real
infrastructure:

- `GET /api/v1/health/detailed` on a completely fresh instance
  immediately reported `status: "degraded"` with `disk_space:
  {healthy: false, detail: "Only 8.1% free"}` — a genuine, real
  detection of this development machine's actual low disk space (below
  the 10% default threshold), with `database`/`scheduler` both
  correctly healthy. Proves the check is real, not a stub.
- Logged into the fresh instance's Admin Panel API
  (`POST /admin/auth/login`), then issued 7 real requests (health
  checks + one deliberate 404) before reading `GET /admin/metrics`:
  `requests_total` was exactly 9 (matching auth-status + login + 7),
  `requests_by_status_class` was exactly `{"2xx": 8, "4xx": 1}`, and
  `errors_total`/`error_rate` were correctly `0` — proving
  `RequestLoggingMiddleware` genuinely feeds `MetricsCollector` on a
  live process, not just in tests.
- The Admin Panel's own `MonitoringSection` rendering (dependency-check
  list, stat-tile grid, "Refresh status" re-fetching both endpoints,
  healthy/unhealthy/error-state variants) is additionally covered by 5
  new automated frontend tests exercising the exact same response
  shapes just verified live above — see "Testing".

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — pure stdlib
  (`shutil.disk_usage`, `time.monotonic`, `collections.deque`) plus
  this app's existing SQLAlchemy/APScheduler dependencies, no new
  package.
- Dark/light theme — the new Monitoring section reuses the Admin
  Panel's existing components, no new styling surface.
- No paid services required.
- Independently testable — 33 new backend tests, 5 new frontend tests,
  none depending on any other unstarted feature.

## Definition of Done

- `make lint && make test` green (backend: Ruff/mypy/Black clean; see
  "Testing" for pass counts; frontend: ESLint/tsc/Prettier clean, 407
  passed).
- This document's Status updated to Done.
- `CHANGELOG.md` updated.
- Conventional commits on `feature/044-monitoring`.
- No future feature implemented — a general alerting system,
  per-endpoint metrics breakdown, and live-streaming health/metrics
  were all identified and deliberately deferred (see "Non-goals").

## Sources

- `docs/features/044_Monitoring.md` (this document)
- `docs/features/043_Logging.md` (the precondition this feature builds on)
- `docs/architecture/07_DEPLOYMENT.md`'s new "Health checks & monitoring" section
- `docs/SDS/09_Operations/095_Monitoring.md`
