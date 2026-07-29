# Dependency Graph

Two things, both verified against the actual code (grepped, not assumed) as
of 2026-07-09: internal module dependencies (what's enforced by
`import-linter`) and external package dependencies (what's installed).

**Not yet reconciled with `007_Dashboard`/`010_Plugin_Framework`/
`008_Settings`** — the internal-dependency graphs below predate all three
and don't show `app.core.plugins`, `app.api.v1.endpoints.{plugins,settings}`,
`app.domain/services/repositories.settings*`, `app.db.models`, or the
frontend's `components/dashboard/`. The external dependency tables *are*
current (alembic added below). Full reconciliation of the internal graphs
is a separate pass, not done as a side effect of this feature.

## Internal — backend (`backend/app/`)

```
app.main
  -> app.api.v1.router
  -> app.core.config
  -> app.core.logging
  -> app.core.scheduler

app.api.v1.router
  -> app.api.v1.endpoints.health
  -> app.api.v1.endpoints.config

app.api.v1.endpoints.health
  -> app.core.config

app.api.v1.endpoints.config
  -> app.core.config

app.db.session
  -> app.core.config

app.core.logging
  -> app.core.config

app.core.scheduler
  -> (no internal imports — apscheduler only)

app.domain, app.services, app.repositories
  -> (empty — no imports yet)
```

**Enforced direction**: `api -> services -> repositories -> domain`, one-way,
via `import-linter` (`backend/pyproject.toml`'s `[tool.importlinter]`), run
in CI and `make lint`. `core` and `db` are deliberately excluded from that
ordering — cross-cutting infrastructure, importable by any layer. Verified
this contract actually fails on a real violation (tested, then reverted) —
see `docs/architecture/01_SYSTEM_ARCHITECTURE.md`.

## Internal — frontend (`frontend-dashboard/src/`)

```
App.tsx
  -> api/useHealth (hook)
  -> components/HealthStatus
  -> components/ThemeToggle

components/HealthStatus
  -> api/useHealth (type only: HealthState)

components/ThemeToggle
  -> theme/useTheme

theme/ThemeProvider
  -> theme/ThemeContext

theme/useTheme
  -> theme/ThemeContext

api/useHealth
  -> api/health

api/health
  -> api/client
```

**Enforced direction**: ESLint's `import/no-restricted-paths`
(`frontend-dashboard/eslint.config.js`) mirrors the backend's `import-linter`
— `src/api` and `src/theme` (cross-cutting infrastructure, like backend's
`core`/`db`) cannot import from `src/components`, `src/routes`, or `src/app`,
run in `make lint`. Requires the `import/resolver` `node` setting with
`.ts`/`.tsx` extensions explicitly listed — without it the rule silently
never fires, since the default resolver can't resolve TS imports at all.

## External — backend (`backend/pyproject.toml`)

| Package | Version constraint | Purpose |
|---|---|---|
| fastapi | `>=0.115,<1.0` | Web framework |
| uvicorn[standard] | `>=0.32,<1.0` | ASGI server |
| pydantic | `>=2.9,<3.0` | Data validation (FastAPI dependency) |
| pydantic-settings | `>=2.5,<3.0` | Env-var-driven config (`core/config.py`) |
| sqlalchemy | `>=2.0,<3.0` | ORM / DB engine (`db/`) |
| apscheduler | `>=3.10,<4.0` | Background job scheduler (`core/scheduler.py`), no jobs yet |
| alembic | `>=1.13,<2.0` | Database migrations (`alembic/`) — added for `008_Settings`, the first feature needing real persistence |

Dev-only (`[project.optional-dependencies].dev`):

| Package | Purpose |
|---|---|
| pytest, pytest-cov | Test runner + coverage |
| httpx | Required by FastAPI's `TestClient` |
| ruff | Linting |
| black | Formatting |
| mypy | Strict type-checking |
| import-linter | Architecture-boundary enforcement (see above) |

## External — frontend (`frontend-dashboard/package.json`)

| Package | Purpose |
|---|---|
| react, react-dom | UI framework |
| framer-motion | Animation (health card, theme toggle transitions) |

Dev-only:

| Package | Purpose |
|---|---|
| vite, @vitejs/plugin-react | Build/dev server |
| typescript | Type-checking |
| tailwindcss, @tailwindcss/vite | Styling |
| eslint, @eslint/js, typescript-eslint, eslint-plugin-react-hooks, eslint-plugin-react-refresh, eslint-plugin-import, eslint-config-prettier | Linting |
| prettier | Formatting |
| vitest, @vitest/coverage-v8, jsdom | Unit/integration testing |
| @testing-library/react, @testing-library/jest-dom, @testing-library/user-event | Component testing utilities |

## External — E2E (`tests/package.json`)

| Package | Purpose |
|---|---|
| @playwright/test | Browser-driven E2E testing, spans both services |

## Cross-package dependency (deliberately absent)

`frontend-dashboard` and `backend` share **no code** today — `shared/` is
reserved for this but empty. The only coupling is the REST contract itself
(`GET /api/v1/health`'s JSON shape, hand-copied into
`frontend-dashboard/src/api/health.ts`'s `HealthResponse` interface).

### `snake_case` JSON vs. a generated/transformed TypeScript client — resolved by `038_Mobile_API`

This item used to say "revisit once a second client exists." `038_Mobile_API`
is that revisit — see docs/features/038_Mobile_API.md's own "Casing/client-
generation decision" for the full writeup. Short version: **keep `snake_case`
JSON, do not introduce a generated/transformed client yet.**

- No second client exists *yet* — `039_Android_App`'s own framework (native
  vs. React Native) is still explicitly undecided (see that feature's own
  precondition, deliberately not resolved here — this feature defines the
  API contract `039`/`040` will consume, not which framework consumes it).
  An OpenAPI-generated **TypeScript** client is only useful if `039` turns
  out to be React Native; if it's native (Swift/Kotlin), a TS client is
  irrelevant to it and this codebase would have built tooling for nothing.
- Every REST endpoint already has a real Pydantic `response_model` (see
  `docs/architecture/04_API_GUIDELINES.md`), so FastAPI's auto-generated
  `/openapi.json` is already a complete, accurate source a codegen tool
  (e.g. `openapi-typescript`, `orval`) could consume the moment it's
  actually needed — no new backend work would be required to unblock this
  later, only a frontend-side tooling decision.
- **The actual trigger, now made concrete**: adopt an OpenAPI-generated
  TypeScript client only once `039_Android_App` is confirmed to use a
  TypeScript-capable framework (React Native) — at that point `shared/`
  finally gets real content (the generated client, consumed by both
  `frontend-dashboard` and the mobile app), resolving this section's own
  "reserved but empty" status in the same pass. If `039` goes native, this
  item stays exactly as it is today (hand-copied `snake_case` interfaces,
  fine at this scale — see `docs/architecture/02_REPOSITORY_STRUCTURE.md`).

## Not yet covered

No dependency-vulnerability scanning (`pip-audit`, `npm audit` in CI, or
similar) exists yet — see [BACKLOG.md](BACKLOG.md).
