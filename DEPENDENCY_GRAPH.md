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

## External — mobile (`frontend-mobile/package.json`)

Added by `039_Android_App` — see that feature's own "Framework decision"
for why React Native (bare CLI, not Expo) over native Kotlin.

| Package | Purpose |
|---|---|
| react, react-native | UI framework (RN 0.86.2, React 19.2.3) |
| @react-navigation/native, @react-navigation/native-stack, react-native-screens, react-native-safe-area-context | Navigation shell |

Dev-only:

| Package | Purpose |
|---|---|
| @react-native-community/cli, @react-native/babel-preset, @react-native/metro-config | Build/dev tooling (the RN equivalent of Vite for the dashboard) |
| typescript, @react-native/typescript-config | Type-checking |
| eslint, @react-native/eslint-config, prettier | Linting/formatting |
| jest, @react-native/jest-preset, react-test-renderer | Unit/integration testing |
| @testing-library/react-native | Component testing utilities |
| react-native-dotenv | `.env` → `@env` import, mirrors the dashboard's own `VITE_`-prefixed env var pattern with RN's own babel-based equivalent |

Native, per-platform (not npm packages): the Android Gradle project under
`frontend-mobile/android/` requires JDK 17 (React Native 0.86's Android
Gradle Plugin minimum) — see `039_Android_App`'s "Toolchain note".

## External — E2E (`tests/package.json`)

| Package | Purpose |
|---|---|
| @playwright/test | Browser-driven E2E testing, spans both services |

## Cross-package dependency (deliberately absent)

`frontend-dashboard` and `backend` share **no code** today — `shared/` is
reserved for this but empty. The only coupling is the REST contract itself
(`GET /api/v1/health`'s JSON shape, hand-copied into
`frontend-dashboard/src/api/health.ts`'s `HealthResponse` interface).

### `snake_case` JSON vs. a generated/transformed TypeScript client — resolved by `038_Mobile_API`, confirmed by `039_Android_App`

This item used to say "revisit once a second client exists." `038_Mobile_API`
is that revisit — see docs/features/038_Mobile_API.md's own "Casing/client-
generation decision" for the full writeup. Short version: **keep `snake_case`
JSON, do not introduce a generated/transformed client yet.**

- A second client now exists — `039_Android_App` resolved
  `frontend-mobile/`'s framework decision: **React Native (TypeScript)**,
  not native Kotlin/Jetpack Compose. This is exactly the condition `038`
  named as the trigger for reconsidering codegen.
- Every REST endpoint already has a real Pydantic `response_model` (see
  `docs/architecture/04_API_GUIDELINES.md`), so FastAPI's auto-generated
  `/openapi.json` is already a complete, accurate source a codegen tool
  (e.g. `openapi-typescript`, `orval`) could consume the moment it's
  actually needed — no new backend work required to unblock this.
- **`039` still deliberately did not adopt codegen yet** — see that
  feature's own "Casing/client-generation decision, revisited": bundling a
  new codegen pipeline into the same change that first proves the native
  Android build toolchain works (JDK 17, a real `gradlew assembleDebug`)
  would have conflated two separate risks. `frontend-mobile/src/api/`
  hand-copies `snake_case` interfaces, matching `frontend-dashboard`'s own
  convention exactly.
- **Real, now-unblocked follow-up**: generate an OpenAPI TypeScript client
  from `/openapi.json` and move it into `shared/` (still reserved, still
  empty), consumed by both `frontend-dashboard` and `frontend-mobile`. Not
  scheduled as its own numbered feature yet — tracked here and in
  `BACKLOG.md` as ready-whenever-picked-up, not blocked on anything else.

## Not yet covered

No dependency-vulnerability scanning (`pip-audit`, `npm audit` in CI, or
similar) exists yet — see [BACKLOG.md](BACKLOG.md).
