# 095 Monitoring

Status: **implemented** — see
[docs/features/044_Monitoring.md](../../features/044_Monitoring.md) for
the full "why" writeup. This document is the domain-area reference; the
feature doc is the authoritative source.

## Purpose

Dependency-aware health checks (database, scheduler, disk space) beyond
the existing bare liveness endpoint, and basic in-process request/error
rate metrics — both surfaced in the Admin Panel — so a self-hoster can
tell "is this instance actually working" without a paid APM service or
external monitoring stack.

## Context

`GET /api/v1/health` has existed since Project Setup as a cheap,
always-`200` liveness signal — exactly what `docker-compose.yml`'s own
`HEALTHCHECK` needs, and deliberately not more than that. `043_Logging`
gave the backend structured, request-ID-correlated logs but no
dependency-level health signal and no metrics. This feature builds
directly on both: a new `GET /health/detailed` readiness-style endpoint,
and a `MetricsCollector` fed by `043`'s own `RequestLoggingMiddleware`
rather than a second, parallel request-tracking mechanism.

## User Stories

- As a self-hoster, I can tell at a glance from the Admin Panel whether
  the database, background scheduler, and disk space are all healthy,
  without SSHing in or reading raw logs.
- As a self-hoster running on a Raspberry Pi, I get an explicit warning
  before the SD card actually fills up, not just a mysterious failure
  once it does.
- As a self-hoster who wants real external monitoring (an uptime
  checker, a Kubernetes-style readiness probe), I have a single
  dependency-aware endpoint to point it at instead of building my own
  health logic.
- As a self-hoster debugging "is my instance under unusual load right
  now," I can see current request/error rates in the Admin Panel.

## Functional Requirements

See `044_Monitoring.md`'s own "Scope"/"Backend Design"/"APIs" sections
for the full specification.

## Non-functional Requirements

- Cross platform: pure stdlib (`shutil.disk_usage`) plus the app's
  existing SQLAlchemy/APScheduler dependencies — no new dependency,
  works identically on Raspberry Pi, Linux, Windows, Docker.
- No paid subscriptions: no external APM/monitoring service integration
  of any kind.
- Bounded memory: `MetricsCollector`'s rolling window is capped
  (`_MAX_WINDOW_ENTRIES`), the same "bounded regardless of volume"
  posture `043_Logging`'s own rotation policy already established.

## UI

- Dark mode / light mode: inherited from the Admin Panel's existing
  `Card`/`Button`/`Text`/`Skeleton` components, no new styling surface.
- Glassmorphism: unchanged — reuses the admin panel's existing visual
  language.
- Responsive: the section is a `sm:col-span-2` `Card`, with the request-
  activity stats laid out in a `grid-cols-2 sm:grid-cols-4` tile row.
- Accessibility: dependency-check healthy/unhealthy status is
  communicated via text ("Healthy" / the failure detail), not color
  alone; a single "Refresh status" button re-fetches both health and
  metrics.

## Backend

- FastAPI: `GET /health/detailed` in `app/api/v1/endpoints/health.py`
  (public, no auth — same posture as the pre-existing `GET /health`),
  `GET /admin/metrics` in `app/api/v1/endpoints/admin.py` (behind the
  existing `require_admin_session` dependency).
- Clean Architecture: `app/domain/health.py` (pure domain —
  `DependencyCheck`, `HealthReport`) → `app/services/health_service.py`
  (the only service layer involved — no repository, since checks read
  live infrastructure state, not persisted data).
- Service Layer: `HealthService` is the sole owner of dependency-check
  logic — defensive by design, every check catches broadly so a broken
  dependency reports `healthy=False` rather than raising and turning
  the health endpoint itself into a 500.
- Repository Layer: not used by this feature.
- Cross-cutting: `app/core/metrics.py`'s `MetricsCollector` is fed
  directly by `043_Logging`'s `RequestLoggingMiddleware` (constructor-
  injected, not a second middleware) on every request, success or
  exception path alike.

## Database

No new table, no migration. Dependency checks read live infrastructure
state (a `SELECT 1`, `scheduler.running`, `shutil.disk_usage()`); metrics
are in-memory/process-lifetime only, the same posture `043_Logging`'s
own runtime log-level override already established — see
`044_Monitoring.md`'s "Non-goals" for why persisting either was
deliberately out of scope.

## APIs

See `044_Monitoring.md`'s "APIs" section for the full request/response
contract of both endpoints.

## WebSocket Events

None — metrics/health are pull-based (a "Refresh status" button), not
pushed live. See `044_Monitoring.md`'s "Non-goals".

## Configuration

`HEALTH_MIN_DISK_FREE_PERCENT` (env-only, default `10.0`) — see
`044_Monitoring.md`'s "Configuration" table.

## Test Plan

See `044_Monitoring.md`'s "Testing" section for the full breakdown (25
backend unit tests, 8 backend integration tests, 5 new frontend tests).

## Manual QA

See `044_Monitoring.md`'s "Manual QA" section.

## Claude Code Prompt

See the original brief quoted in `044_Monitoring.md`'s Git history
(`feature/044-monitoring`).

## Definition of Done

See `044_Monitoring.md`'s "Definition of Done".
