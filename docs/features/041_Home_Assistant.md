# 041 Home Assistant

## Status: Done

The first real plugin built against the extension point `010_Plugin_Framework`
defined — a plugin integrating with a self-hosted Home Assistant instance
(entities, states, service calls) via its REST API, packaged under
`plugins/home-assistant/` and mounted through the plugin framework's own
registration mechanism, not ad hoc router edits. First Phase 8 (Plugin
Ecosystem) feature; `042_Device_Control` remains not started, so Phase 8
does not close yet.

## Precondition check

The brief's own precondition: `010`'s plugin interface must exist and be
stable before this feature starts. Confirmed — `ROADMAP.md`'s Phase 1
table and `docs/architecture/05_PLUGIN_SDK.md`'s own status line both
already said "Implemented," and `plugins/hello-plugin/` is a real,
working reference plugin discovered and mounted by the running app. This
is genuinely the first plugin to exercise the contract beyond that
trivial single-file reference, and — per the brief's own instruction —
any friction hit while building it was treated as signal to fix `010`'s
SDK, not work around it here. One real fix resulted; see "SDK fix:
multi-file plugin support" below.

## Scope

A plugin package under `plugins/home-assistant/` that talks to a
self-hosted Home Assistant instance's REST API: list entities and their
current state, and call an arbitrary `domain.service` (e.g.
`light.turn_on`). Config lives in this app's existing Settings
(`homeassistant_base_url`) and Secrets (a long-lived access token)
mechanisms, mounted at `/api/v1/plugins/home-assistant` via
`register_plugins()`, with a dashboard widget that lists entities and can
toggle light/switch domains. Optional/disableable — the app works fully
with no Home Assistant instance configured, the same fail-soft posture
every other integration (`023_Weather`, `025_Spotify`, `026_YouTube`,
`034_Search`, `022_Google_Calendar`) already established.

## SDK fix: multi-file plugin support

`010`'s original `_load_plugin_module` loaded `plugin.py` as a bare
top-level module with no package context — meaning a multi-file plugin's
`plugin.py` could not use relative imports (`from .domain import X`) to
reach a sibling module. `hello-plugin` never exercised this since it's
single-file. This plugin genuinely needs more than one file (`domain.py`,
`provider.py`, `service.py`, `router.py`, `plugin.py`) — the exact same
domain/provider/service/router layering every core feature in this app
already uses (see `docs/architecture/01_SYSTEM_ARCHITECTURE.md`), which a
plugin has no reason to abandon just because it's a plugin.

Verified the gap was real before designing a fix: wrote a throwaway
multi-file plugin in a scratch directory and confirmed `discover_plugins`
failed to load it with the original code.

**Rejected fix**: adding the plugin's directory to `sys.path` so a plain
`import domain` resolves. This would let two different plugins that each
happen to have a same-named sibling module (e.g. two plugins each with
their own `domain.py`) collide in `sys.modules["domain"]` — whichever
loaded first would "win" for both, a real correctness bug for a
multi-plugin deployment.

**Fix shipped**: each plugin gets its own per-plugin namespace package
(`app/core/plugins.py`'s `_ensure_plugin_namespace_package`, via
`importlib.util.spec_from_loader(..., is_package=True)` with
`submodule_search_locations` scoped to just that plugin's directory), and
`plugin.py` now loads as `{package_name}.plugin` — an ordinary submodule
of that package — so relative imports resolve correctly and stay isolated
per-plugin, with no `__init__.py` needed on disk. Verified via two
throwaway multi-file plugins with same-named sibling modules, confirmed
independently resolving with no collision through both `discover_plugins()`
and real HTTP requests.

A second, subtler bug was caught and fixed proactively during this same
work, before it could cause a real failure: an initial version of
`_ensure_plugin_namespace_package` was fully idempotent (skip re-creating
if the package name was already in `sys.modules`), which is unsafe
because this app's own test suite reuses generic plugin directory names
(e.g. `"example-plugin"`) across different tests with different
`tmp_path` locations — a stale `submodule_search_locations` could point
at an already-deleted directory from an earlier test. Fixed by always
refreshing the package's search path on every call, even when reusing the
existing module object.

A new public helper, `import_plugin_submodule(plugin_dir, submodule_name)`,
was added alongside the fix — it lets a plugin's own unit tests import its
`service.py`/`provider.py`/`domain.py` directly (with correctly-resolving
relative imports), the same seam this feature's own backend tests use to
test `provider.py`/`service.py` in isolation without going through full
HTTP-level integration testing for every case.

See `docs/architecture/05_PLUGIN_SDK.md`'s "Learnings from
041_Home_Assistant" for the full writeup, including two more findings that
did *not* require an SDK change.

## API surface decision

Deliberately **REST only**, despite the brief mentioning "REST/WebSocket
API." Every existing external integration in this app (`023_Weather`,
`025_Spotify`, `026_YouTube`, `024_News`, `022_Google_Calendar`) is
request/response REST-poll-based, not a persistent outbound connection.
Home Assistant's REST API alone fully covers "entities, states, service
calls" (`GET /api/states`, `POST /api/services/{domain}/{service}`).
Home Assistant's WebSocket API's real advantage is live push, which isn't
needed here — the dashboard widget already polls on mount like every
other widget, and this app has no existing precedent for a plugin
maintaining a persistent outbound connection with its own
reconnect/backoff lifecycle. Adding one would be disproportionate
complexity for this pass. Documented as deliberate, honest future scope,
not implemented.

## Settings/Secrets ownership decision

Wiring `homeassistant_base_url` into Settings required touching core
files (`app/domain/settings.py`'s `SettingKey` enum and
`EffectiveSettings` dataclass, `app/services/settings_service.py`,
`app/api/v1/endpoints/settings.py`) — concluded this is **not** itself
"SDK friction requiring a `010` fix." Settings is a fixed-schema,
core-owned mechanism with no plugin extension point, and every Phase 5
integration (Weather/Spotify/YouTube/News/Calendar) already touches these
same files for its own non-sensitive config — a plugin doing the same
thing it would need to do as a core feature is simply how the existing,
general mechanism is exercised, not a gap in it. Secrets
(`SecretsService`), by contrast, is already fully generic — arbitrary
caller-chosen name, no fixed enum — so the long-lived access token
(`homeassistant_token`) needed zero core changes, wired entirely inside
the plugin's own `router.py` via `PUT`/`DELETE /token`, mirroring
`weather.py`'s `PUT`/`DELETE /api-key` exactly.

## Dashboard surface decision

The dashboard widget (`frontend-dashboard/src/components/dashboard/HomeAssistantWidget.tsx`)
is a hand-written React component calling the plugin's namespaced REST API
(`/api/v1/plugins/home-assistant/...`) directly, the same shape every
other widget in this app already uses — **not** a dynamic,
backend-declared plugin-UI-registration mechanism. This matches `010`'s
own explicit Non-goal ("No frontend/UI extension point... a dashboard
surface for plugin-contributed UI is future scope, not 010") and avoids
speculative over-engineering for a single plugin — this codebase's own
repeated "revisit only when a real, concrete feature needs it" discipline.
`frontend-dashboard/src/dashboard/widgetLayout.ts`'s `DASHBOARD_WIDGET_IDS`
gained `"home_assistant"` as its first plugin-contributed entry, mirroring
`backend/app/domain/dashboard_layout.py`'s own tuple exactly.

## Non-goals

- **No WebSocket support.** See "API surface decision" above.
- **No dynamic plugin-UI-registration mechanism.** See "Dashboard surface
  decision" above — genuinely out of `010`'s scope, not deferred SDK
  friction.
- **No changes to the `Plugin` ABC's lifecycle-hook signatures.**
  Discovered that `on_startup()`/`on_shutdown()` receive no `app`
  reference, so a plugin can't attach a service instance to `app.state`
  the way a core feature's own `create_app()` code does. Worked around
  via a module-level singleton in `router.py` (constructed once at
  import time from `get_settings()`'s env-only
  `homeassistant_max_entities`/`homeassistant_timeout_seconds` knobs) —
  a real, documented workaround pattern, not a hack, and deliberately
  *not* a reason to change the `Plugin` contract for a need only one
  plugin has hit so far. Flagged in the SDK doc as the trigger to revisit
  if a future plugin needs genuine `app.state` access.
- **No `042_Device_Control`.** This feature does not implement future
  work — Phase 8 remains open.

## Non-functional Requirements

- Cross platform: no new native dependency — `httpx` (already a core
  dependency, used by `023_Weather`'s own provider) is the only import
  `provider.py` needs.
- No paid services: Home Assistant is self-hosted by the operator, same
  posture as every other "bring your own instance" integration.
- Must not break previously implemented features — verified: full
  backend suite green except the pre-existing, unrelated voice/audio
  environment baseline failures (see "Testing"); full frontend suite
  green.
- Optional/disableable: `GET /status` reports `{"available": false}` and
  every other route fails soft (`503`) with no `homeassistant_base_url`
  configured — the default state.

## Backend Design

- `backend/app/core/plugins.py`: the SDK fix — see "SDK fix" above.
  `plugin_package_name`, `_ensure_plugin_namespace_package`,
  `import_plugin_submodule` (new, public), `_load_plugin_module`
  rewritten to load `plugin.py` as `{package}.plugin`.
- `plugins/home-assistant/domain.py`: `HAEntity` (frozen dataclass),
  `HomeAssistantProviderError`, `HomeAssistantProvider` (Protocol) —
  framework-independent, mirrors `backend/app/domain/weather.py`'s own
  domain/provider split.
- `plugins/home-assistant/provider.py`: `HomeAssistantApiProvider` — an
  `httpx`-based REST client (`GET /api/states`,
  `POST /api/services/{domain}/{service}`), injectable `transport` for
  tests (mirrors `openweathermap_provider.py`'s own precedent).
- `plugins/home-assistant/service.py`: `HomeAssistantUnavailable`,
  `HomeAssistantService` — validates configured base URL/token are
  present, wraps provider failures, applies the `max_entities` cap and
  optional `domain` filter.
- `plugins/home-assistant/router.py`: `GET /status`, `GET /entities`,
  `POST /services/{domain}/{service_name}`, `PUT`/`DELETE /token`. A
  module-level `_service` singleton — see "Non-goals" above for why.
- `plugins/home-assistant/plugin.py`: `HomeAssistantPlugin(Plugin)`,
  `slug="home-assistant"`, `min_core_version="0.2.0"`.
- `backend/app/domain/settings.py`: `SettingKey.HOMEASSISTANT_BASE_URL`,
  `EffectiveSettings.homeassistant_base_url`.
- `backend/app/services/settings_service.py`:
  `update_homeassistant_base_url`, resolution wired into
  `get_effective_settings()`.
- `backend/app/api/v1/endpoints/settings.py`: `homeassistant_base_url` in
  both `SettingsResponse`/`SettingsUpdate`, validated (`validate_short_text`,
  ≤500 chars), clearable to `null`.
- `backend/app/domain/dashboard_layout.py`: `"home_assistant"` appended to
  `DASHBOARD_WIDGET_IDS` — the first widget id contributed by a plugin.

## Database

None. No new table — configuration is a Setting (`homeassistant_base_url`)
plus a Secret (`homeassistant_token`), both using existing persistence.

## APIs

| Method | Path | Body/Query | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/plugins/home-assistant/status` | — | `{"available": bool}` | `true` only once both base URL and token are configured. |
| `GET` | `/api/v1/plugins/home-assistant/entities` | `?domain=` (optional) | `{"entities": [HAEntity...]}` | `503` if not configured or the instance is unreachable. |
| `POST` | `/api/v1/plugins/home-assistant/services/{domain}/{service_name}` | `{"entity_id"?: str, "data"?: object}` | `204` | `503` if not configured or the call fails. |
| `PUT` | `/api/v1/plugins/home-assistant/token` | `{"token": str}` | `{"configured": true}` | `503` if `SECRET_ENCRYPTION_KEY` isn't configured. `422` for a blank/overlong token. |
| `DELETE` | `/api/v1/plugins/home-assistant/token` | — | `204` | Idempotent. |
| `PATCH` | `/api/v1/settings` | `{"homeassistant_base_url"?: str \| null}` | `SettingsResponse` | Same clearable-to-`null` shape as `weather_location`. |

Every existing endpoint in the app is textually unchanged.

## WebSocket Events

None. See "API surface decision" above.

## Configuration

| Setting | Env var | Default | DB-overridable |
|---|---|---|---|
| Instance base URL | `HOMEASSISTANT_BASE_URL` | `None` (disabled) | Yes (`homeassistant_base_url`) |
| Max entities returned | `HOMEASSISTANT_MAX_ENTITIES` | `100` | No — deployment knob only, read once at `router.py` import time (see "Non-goals" above). |
| Request timeout (s) | `HOMEASSISTANT_TIMEOUT_SECONDS` | `10.0` | No — same reasoning. |
| Access token | — | unset | Secret only (`PUT`/`DELETE /token`), never a plain Setting. |

## Testing

- **Core plugin-framework unit tests** (`backend/tests/unit/test_plugins.py`):
  2 new tests proving a multi-file plugin loads and two same-named
  sibling modules across different plugins don't collide, plus 3 new
  tests for `import_plugin_submodule` (direct import, works without
  prior discovery, returns the same module object on a second call).
- **Plugin-specific unit tests**: `test_home_assistant_provider.py` (11 —
  `httpx.MockTransport`-based, mirrors `test_openweathermap_provider.py`'s
  pattern, imported via `import_plugin_submodule`), `test_home_assistant_service.py`
  (10 — a fake `HomeAssistantProvider`, covers unconfigured/missing-token/
  provider-failure/domain-filter/max-entities-truncation cases).
- **Plugin-specific integration tests**: `test_home_assistant_plugin_api.py`
  (20) — exercised through the real `client` fixture, whose default
  `PLUGINS_DIR` is the repo-root `plugins/` (the real deployment
  directory), covering unconfigured→`503`/unavailable, a fake-provider
  success path (swapped onto the router module's `_service` singleton,
  the same seam `router.py` itself documents), token
  set/clear/idempotent-delete, OpenAPI coverage, and a smoke check that
  the rest of the app still works with Home Assistant unconfigured.
- **Settings extension tests**: 5 new unit tests
  (`test_settings_service.py`) and 6 new integration tests
  (`test_settings_api.py`) for `homeassistant_base_url`, mirroring the
  exact `weather_location` test pattern; 6 pre-existing full-JSON-equality
  fixtures in `test_settings_api.py` updated to include the new field and
  the `home_assistant` dashboard-layout entry.
- **Fixed two pre-existing tests broken by the SDK fix's module-naming
  change**: `test_plugins_api.py`'s lifecycle tests indexed
  `sys.modules["_digital_chintu_plugin_lifecycle-plugin"]` directly —
  updated to `...lifecycle-plugin.plugin"` (the new submodule path).
  Renamed `test_plugins_endpoint_lists_the_reference_hello_plugin` to
  `test_plugins_endpoint_lists_every_real_plugin` since the real
  `plugins/` directory now discovers two plugins, not one.
- **A real mypy gap, closed, not suppressed**: `make lint`'s `mypy`
  invocation (`cd backend && mypy .`) covers `backend/` including
  `backend/tests/`, but *not* `plugins/` — confirmed by running
  `mypy --namespace-packages --explicit-package-bases ../plugins/home-assistant`
  explicitly, which found 2 real `no-any-return` errors in the plugin's
  own code (fixed via explicit type annotations, not `# type: ignore`)
  that a bare `make lint` run would never have surfaced. A related gap
  surfaced once the *test* files (which live inside `backend/`, so are
  in scope) started dynamically importing plugin modules via
  `import_plugin_submodule`: mypy has no static type information for a
  module loaded at runtime, so functions annotated with the
  dynamically-loaded class as a return type produced `no-any-return`/
  `attr-defined` errors. Fixed by annotating those helpers `-> Any`
  explicitly (the honest type, given mypy genuinely can't know more) and
  one `# type: ignore[attr-defined]` for assigning to the dynamically-loaded
  router module's own `_service` attribute — the same precedent
  `test_weather_api.py` already set for `client.app.state.weather_service = ...`.
  Full `mypy .` re-run confirmed clean (268 source files) after the fix.
  See `docs/architecture/05_PLUGIN_SDK.md`'s "Learnings" for the write-up.
- **Frontend**: `useHomeAssistant.test.tsx` (5 — status/entity-list
  loading, `503`→unavailable, non-`503`→error, toggle calling
  `turn_on`/`turn_off` and reloading), `HomeAssistantWidget.test.tsx` (4 —
  unavailable hint, empty state, entity listing with friendly-name
  fallback, toggle button shown only for light/switch domains),
  `SettingsPage.test.tsx` gained 6 new tests (populate/save/clear the
  Home Assistant URL field, save/clear/error-handling for the access
  token field) plus a fixture (`baseSettings`) and an exact-equality
  assertion updated to include the new field.
- Full backend suite: 1448 passed, 1 skipped (environment-specific,
  pre-existing), 9 failed — all 9 are the pre-existing, unrelated
  voice/audio-dependency baseline (`test_conversation_api.py`,
  `test_stt_api.py`, `test_tts_api.py`, `test_wake_word_api.py`,
  `test_stt_runtime.py`, `test_tts_runtime.py`, `test_voice_runtime.py`),
  confirmed identical to the baseline before this feature's changes.
  Full frontend suite: 368 passed, 0 failed.

## Manual QA

Performed against the repo's real dev backend and dashboard (not just the
test suites):

1. `GET /api/v1/plugins` — confirmed both `hello-plugin` and
   `home-assistant` listed, `enabled: true`.
2. `GET /api/v1/plugins/home-assistant/status` with nothing configured —
   confirmed `{"available": false}`.
3. `GET /api/v1/plugins/home-assistant/entities` with nothing configured
   — confirmed `503` with a friendly detail message.
4. `GET /api/v1/settings` — confirmed `homeassistant_base_url` present
   (`null` by default) and `"home_assistant"` present in
   `dashboard_layout`.
5. `PUT /api/v1/plugins/home-assistant/token` — confirmed `503` in this
   dev environment (`SECRET_ENCRYPTION_KEY` unset locally, the same
   pre-existing, unrelated gap `023_Weather`'s own API-key endpoint has
   in this same environment) — correct fail-soft behavior, not a bug in
   this feature.
6. Loaded the real dashboard in a browser against the real backend —
   confirmed the Home Assistant widget renders its unavailable message,
   positioned correctly in the widget grid, with every other widget
   (Weather, Reminders, To-do, Shopping, Calendar, News, Files, Photo
   Frame) rendering exactly as before.
7. Loaded the real Settings page — confirmed the "Home Assistant URL"
   text field and "Long-lived access token" write-only field (with Save/
   Clear buttons) render correctly, and `"Home Assistant"` appears in the
   dashboard-layout drag/toggle editor's widget list.
8. Checked the browser's network log and console — confirmed
   `GET .../status` returns `200`, `GET .../entities` returns `503` (both
   the requests the widget's own hook makes on mount), and zero console
   errors.

All eight steps confirmed the expected behavior; step 6/7 confirmed the
dashboard/settings clients genuinely weren't broken by this feature's
changes, not just that their own test suites still pass.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — no new native
  dependency; `httpx` is already cross-platform and already a core
  dependency.
- Dark and light themes: unaffected — `HomeAssistantWidget` reuses the
  existing `WidgetCard`/`Text`/`AriaButton` components, same as every
  other widget.
- No paid services required — Home Assistant is self-hosted by the
  operator.
- Feature is independently testable and does not break previously
  implemented features — verified above.

## Definition of Done

- `backend/app/core/plugins.py` (SDK fix), `plugins/home-assistant/`
  (`domain.py`, `provider.py`, `service.py`, `router.py`, `plugin.py`),
  `backend/app/domain/settings.py`, `backend/app/services/settings_service.py`,
  `backend/app/api/v1/endpoints/settings.py`,
  `backend/app/domain/dashboard_layout.py`.
- `frontend-dashboard/src/api/homeAssistant.ts`, `useHomeAssistant.ts`,
  `src/components/dashboard/HomeAssistantWidget.tsx`, wired into
  `DashboardPage.tsx` and `dashboard/widgetLayout.ts`; `SettingsPage.tsx`
  gained a Home Assistant URL field and a `HomeAssistantTokenField`;
  `api/settings.ts` extended; i18n keys added (English + Spanish, per
  this app's multilingual requirement).
- Backend tests: 51 new (core plugin-framework + plugin-specific unit/
  integration + settings extension), 2 pre-existing tests repaired for
  the SDK fix's module-naming change, 1 renamed to reflect two real
  plugins now existing. Frontend tests: 15 new, 1 fixture/1 assertion
  updated for the new settings field. `make lint && make test` green —
  `ruff`/`mypy`/`import-linter` (backend, including a real mypy gap
  found and fixed, see "Testing"), `eslint`/`tsc` (frontend), both test
  suites (full breakdown above).
- Manual QA performed against a real backend and browser (see above).
- `docs/architecture/05_PLUGIN_SDK.md` updated with a "Learnings from
  041_Home_Assistant" section. `docs/SDS/08_Plugins/080_Home_Assistant.md`
  fleshed out. `plugins/README.md` updated. `ROADMAP.md`'s Phase 1 and
  Phase 8 entries updated (Phase 8 does not close —
  `042_Device_Control` not started). `BACKLOG.md`'s "Before Phase 1"
  item updated. `CHANGELOG.md` updated.

## Sources

- `023_Weather`'s Setting/Secret split (`weather_location`/
  `weather_api_key`) — the direct structural template this feature's own
  `homeassistant_base_url`/`homeassistant_token` split follows.
- `010_Plugin_Framework`'s own Non-goals — the direct precedent for
  declining to build a dynamic plugin-UI-registration mechanism or
  WebSocket registration hook for a single plugin's needs.
- `017_Reminders`'s "define the interface, ship an honest stub"
  discipline — echoed here in documenting live-push-via-WebSocket as
  deliberate, undone future scope rather than silently omitting it.

## Git

Branch `feature/041-home-assistant` (on top of `feature/040-web-app`).
Conventional commits. `CHANGELOG.md` updated.
