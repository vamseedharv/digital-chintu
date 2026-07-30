# 042 Device Control

## Status: Done

Voice and dashboard control of smart devices (lights, switches) — **closes
Phase 8 (Plugin Ecosystem)**. Built entirely on `041_Home_Assistant`'s
existing REST integration as the device layer; no second protocol/vendor
integration. Adds `015_Intent_Router` voice handlers ("turn on/off
<device>", "turn on/off the lights") and a "Turn off all lights"
dashboard control, both exercising a genuine new SDK extension:
`Plugin.register_intents()`.

## Precondition check

The brief's own precondition: `010`'s plugin framework must exist and be
stable, and `015_Intent_Router` (if built) is the exposure surface.
Confirmed both — `010` has been implemented since Phase 1, and
`015_Intent_Router` has been Done since Phase 3 (`app/services/intent_router_service.py`,
`app/core/intent/`). `041_Home_Assistant` is also Done, giving this
feature a real device layer to build on rather than a hypothetical one.

## Architecture decision: build on 041, not a second protocol integration

The brief's own scope explicitly offered a choice: control devices
"either through 041's Home Assistant plugin or directly, exposed via the
intent router and/or dashboard controls." **Decision: entirely through
041's Home Assistant plugin — no direct local-network device protocol
(Zigbee/Z-Wave/Hue/Tuya/etc.) integration.**

Reasoning:
- Home Assistant already solves device discovery/protocol translation
  for the overwhelming majority of smart-home hardware — reimplementing
  even a slice of that (e.g. a single vendor's cloud API) would
  duplicate work `041` already gives this app for free, for a narrower
  set of devices.
- A vendor-specific integration would likely require its own API
  keys/cloud account (e.g. a Hue Remote API application, a Tuya IoT
  Platform project) — real friction against this app's own "no paid
  services required" and "works fully offline where practical"
  constraints that Home Assistant's local REST API doesn't have.
- `010`'s own SDK has an explicit Non-goal: "No plugin-to-plugin
  dependency graph or communication." A separate "device control"
  plugin depending on `041`'s Home Assistant plugin isn't supported by
  the framework as it stands, and building a second, independent device
  layer alongside `041`'s would mean two different config surfaces
  (Settings/Secrets) for what a user experiences as "control my
  devices" — a worse result, not a more general one.

Given this, `042` isn't a second plugin package — it **extends
`plugins/home-assistant/`** with a new `intents.py` module, registered
through the plugin's own `plugin.py`. See
`docs/SDS/08_Plugins/080_Home_Assistant.md` (updated) for the combined
domain-area reference.

## SDK extension: `Plugin.register_intents()`

Exposing device control "via the intent router... if 015 exists" is an
explicit deliverable. Attempting it surfaced a real, concrete gap `041`'s
own doc had already flagged as the trigger to revisit: a plugin's
lifecycle hooks (`on_startup()`/`on_shutdown()`) receive no reference to
the FastAPI `app` instance, so a plugin has no way to reach
`app.state.intent_router_service` to register a handler. This is a
genuine, concrete need — not speculative — so `app/core/plugins.py`'s
`Plugin` ABC gained a new optional method:

```python
def register_intents(
    self,
    register_intent: Callable[[IntentHandler], None],
    *,
    make_db_session: Callable[[], AbstractContextManager[Session]],
    get_secret_encryptor: Callable[[], Encryptor | None],
) -> None:
    return None  # default no-op, mirrors router()/on_startup()/on_shutdown()
```

Design notes:
- **Not full `app.state` access.** `041`'s own doc predicted the trigger
  to revisit would be "a real, concrete plugin needs genuine `app.state`
  access" — but the actual need turned out narrower: a way to register
  intents, and a way to resolve Settings/Secrets outside an HTTP request
  (intent routing can be triggered by the voice pipeline's event bus,
  not only `POST /api/v1/intent/route` — see `015`'s own doc). Exposing
  the whole `app` object would be a bigger, less-targeted change than
  this concrete need justifies.
- **`register_intent` is a plain callable** (`IntentRouterService.register`
  itself), not the service instance — `app/core/plugins.py` never
  imports the service layer, matching this app's own layering
  boundary (`app.core` is cross-cutting infrastructure importable by
  layers above it, not the reverse) and mirroring
  `app/services/builtin_intents.py`'s own `register_builtin_intents`
  resolver-callable pattern exactly.
- **`make_db_session`/`get_secret_encryptor` are generic, reusable
  primitives**, not Home-Assistant-specific — `make_db_session` mirrors
  `app/main.py`'s own pre-existing `_make_db_session_factory`;
  `get_secret_encryptor` is a new, analogous "resolve `app.state`
  fresh at call time" resolver, the same discipline
  `_make_search_service_resolver` already established. Any future
  plugin needing Settings/Secrets access from an intent handler can
  reuse both without a further SDK change.
- **Called once, inside `create_app()`** (like `router()`), not inside
  `lifespan()` (unlike `on_startup()`/`on_shutdown()`) — registration
  itself does no I/O (it only builds and stores `IntentHandler`s whose
  `handle` callables run later), the same "no DB access happens here"
  reasoning `register_builtin_intents`'s own call site already
  documents.
- **Fail-soft per plugin**: a plugin raising inside `register_intents()`
  is logged and skipped — the app and every other plugin's own
  registration still proceed, the same asymmetric fail-soft/fail-fast
  split `010`'s own "Validation and failure handling" section already
  established for `on_startup()`/`on_shutdown()`.

**A real bug was caught and fixed during this same work, before it
shipped**: the first version of `plugin.py`'s `register_intents()`
override captured `router.py`'s `_service` singleton *by value* at
`plugin.py`'s own import time (`from .router import _service as
home_assistant_service`) and passed that fixed instance into
`register_home_assistant_intents()`. Since Python module imports are
cached, this value is captured exactly once per process — but
`router.py`'s own docstring already documents `_service` as a mutable
singleton tests (and, in principle, a future re-configuration path)
reassign after the fact. The captured reference would have gone stale
the moment anything swapped `router.py`'s `_service` after this
plugin module was first imported, silently keeping intent handlers on
a different `HomeAssistantService` instance than the REST endpoints
were using. Fixed by resolving `_service` lazily instead: a small
`router.py`-owned accessor, `get_home_assistant_service()`, looked up
*at handler-call time*, not registration time — the same "resolve fresh
via `app.state`, don't cache" discipline `_make_search_service_resolver`
already established, applied to a plugin-owned singleton instead of
`app.state`. Caught by writing an integration test that swaps the fake
provider *after* the app (and this plugin's `register_intents()`) had
already been built — exactly the shape `_install_fake_provider` already
uses for the REST-endpoint tests — and watching it fail before the fix.

## Scope

- `plugins/home-assistant/intents.py`: `register_home_assistant_intents()`
  registers two `IntentHandler`s:
  - **`home_assistant_turn_on`/`home_assistant_turn_off`** — "turn
    on/off <device>", matched against the configured instance's
    `light`/`switch` entities by friendly name (case-insensitive,
    substring either direction — the same rule-based, non-fuzzy
    matching discipline `app/domain/intent.py`'s own module docstring
    already established for this app's intent router as a whole).
  - **A domain-wide "turn on/off the lights" shortcut** — a small,
    explicit set of phrasings ("lights", "the lights", "all lights",
    "all the lights") calls Home Assistant's own REST convention for
    "every entity registered for this service" (`POST
    /api/services/light/turn_on` with no `entity_id`), the exact
    mechanism `041`'s own `call_service` endpoint already supported —
    no new HTTP call shape needed, just a new caller of it.
- `frontend-dashboard/src/api/useHomeAssistant.ts`: a `turnOffAllLights`
  callback reusing the existing `callHomeAssistantService('light',
  'turn_off')` client function with no `entity_id` — the same
  domain-wide call the voice intent makes.
- `frontend-dashboard/src/components/dashboard/HomeAssistantWidget.tsx`:
  a "Turn off all lights" button, shown whenever at least one `light`
  entity exists (regardless of its current state — a fire-and-forget
  bulk command, not a toggle).
- `app/core/plugins.py`: `Plugin.register_intents()` — see "SDK
  extension" above.
- `app/main.py`: `_make_secret_encryptor_resolver()` (new resolver,
  mirrors `_make_search_service_resolver`); a fail-soft loop over every
  *enabled* discovered plugin calling `register_intents()`, inserted
  right after `register_builtin_intents()`.

## Non-goals

- **No direct local-network device protocol integration** (Zigbee/
  Z-Wave/Hue/Tuya/etc.) — see "Architecture decision" above.
- **No new REST endpoints.** The domain-wide "all lights" control reuses
  `041`'s existing `POST /api/v1/plugins/home-assistant/services/{domain}/{service_name}`
  with an empty body — a new caller of existing capability, not new
  capability.
- **No dimming/brightness/color control, no climate/media_player/lock
  domains.** Scoped to the same `light`/`switch` domains `041`'s own
  dashboard toggle already covers — turning a device fully on or off,
  not adjustable device state. Revisit only once a real need for finer
  control surfaces, not speculatively.
- **No general `app.state` access for plugins.** See "SDK extension"
  above — the actual need was narrower than that, and the fix is
  scoped to it.
- **No changes to `on_startup()`/`on_shutdown()`.** Still no `app`
  reference in either — `register_intents()` is a new, separate,
  additive hook, not a retrofit of the existing two.

## Non-functional Requirements

- Cross platform: no new dependency at all — `intents.py` uses only
  `re` (stdlib) plus this app's own existing `app.domain.intent`/
  `app.services.settings_service`/`app.services.secrets_service`
  modules, already cross-platform.
- No paid services: still true unconditionally — Home Assistant is
  self-hosted by the operator, same as `041`.
- Optional/disableable: with no Home Assistant instance configured, both
  intents respond with the same "isn't configured" message `041`'s own
  REST endpoints already return for that case — recognized (so a user
  saying "turn on the kitchen light" gets a real answer, not "I didn't
  understand that"), but not actionable. With the `home-assistant`
  plugin absent or disabled entirely (`ENABLED_PLUGINS`), no
  `register_intents()` call happens at all, and the phrases fall
  through to the generic "I didn't understand that." — proven by a
  dedicated test (`test_a_disabled_plugins_register_intents_is_not_called`).
- Must not break previously implemented features — verified: full
  backend suite green except the pre-existing, unrelated voice/audio
  environment baseline (see "Testing"); full frontend suite green. Two
  genuinely-affected pre-existing tests were updated, not silently
  patched around — see "Testing".

## Backend Design

See "SDK extension" and "Scope" above for the full file list. Layering:
`intents.py` sits in the plugin package (equivalent trust to core code,
per `010`'s own "Trust model"), imports `app.domain.intent`,
`app.repositories.{settings,secrets}_repository`, and
`app.services.{settings,secrets}_service` directly (bypassing
`app/api/v1/deps.py`'s `Depends`-based wiring, which only exists for the
HTTP-request path `router.py` already uses) — the same "construct the
service directly from a DB session" shape `app/main.py`'s own intent
resolvers (`_make_app_name_resolver`, `_make_add_shopping_item_resolver`)
already use for the exact same reason (routing can happen outside any
HTTP request).

## Database

None. No new table, no schema change — reuses `041`'s existing
`homeassistant_base_url` Setting and `homeassistant_token` Secret
unchanged.

## APIs

No new REST endpoints. `POST /api/v1/intent/route` and
`GET /api/v1/intent/status` (both `015_Intent_Router`, unchanged
request/response shape) now additionally recognize
`home_assistant_turn_on`/`home_assistant_turn_off` when the
`home-assistant` plugin is enabled — see "Manual QA" below for real
examples.

## WebSocket Events

None — unchanged. Voice-triggered device control flows through the
existing event-bus path `015` already wired (a `TranscriptionEvent`
routed by `IntentRouterRuntime`), not a new socket.

## Configuration

None new — reuses `041`'s `HOMEASSISTANT_BASE_URL`/
`HOMEASSISTANT_MAX_ENTITIES`/`HOMEASSISTANT_TIMEOUT_SECONDS` env vars and
`homeassistant_base_url` DB Setting/`homeassistant_token` Secret
unchanged.

## Testing

- **Core SDK tests** (`backend/tests/integration/test_plugins_api.py`,
  3 new): a throwaway plugin's `register_intents()` is called when
  enabled and its contributed intent is routable end-to-end through
  `POST /api/v1/intent/route`; a disabled plugin's `register_intents()`
  is not called at all; a plugin raising inside `register_intents()`
  doesn't crash the app or block a sibling plugin's own registration.
- **Plugin-specific unit tests** (`backend/tests/unit/test_home_assistant_intents.py`,
  17 new) — exercised against a real, isolated in-memory DB session
  (`db_session` fixture) and a fake `HomeAssistantProvider`, mirroring
  `test_home_assistant_service.py`'s own approach: matching (leading
  utterance, wake-word-prefixed utterance, turn_on/turn_off don't
  cross-match, unrelated utterances match neither), unconfigured
  fail-soft (no base URL, no token), single-entity turn on/off
  (including partial-name matching, a switch domain, a sensor
  correctly *not* matching, an unknown device name, a missing device
  name), and the domain-wide "all lights" shortcut (three phrasings,
  both directions, and confirming a specifically-named light entity
  still resolves to itself rather than being shadowed by the bulk
  path).
- **Plugin-specific integration tests**
  (`backend/tests/integration/test_home_assistant_plugin_api.py`, 5
  new) — through the real, fully-mounted plugin: both intents appear in
  `GET /api/v1/intent/status`; unconfigured reports the fail-soft
  message via `POST /api/v1/intent/route`; a configured fake-provider
  success path resolves and calls the matched entity (this is the test
  that catches the stale-singleton bug described above — the fake
  provider is installed *after* the app is built, proving the intent
  handler resolves the *current* service, not one captured at plugin-
  import time); the domain-wide "turn off the lights" path; an unknown
  device name reports not-found.
- **Two pre-existing tests genuinely broken by new, correct behavior**
  (not bugs in this feature): `test_intent_api.py`'s
  `test_status_lists_the_built_in_intents` asserted an exact 5-intent
  list — renamed to `test_status_lists_the_built_in_and_plugin_contributed_intents`
  and updated to include the two new ones, since the real `client`
  fixture's real `plugins/` directory now genuinely contributes them.
  `test_route_falls_back_for_an_unrecognized_utterance` used "turn on
  the lights" as its example of *unrecognized* text — now genuinely
  recognized (correctly), so the test was updated to use real gibberish
  instead of silently weakening the assertion.
- **Frontend**: `useHomeAssistant.test.tsx` gained a test for
  `turnOffAllLights` (calls the domain-wide endpoint with an empty
  body, reloads, resets its own loading flag).
  `HomeAssistantWidget.test.tsx` gained three tests (button shown with
  a light entity present, hidden with only a switch present, clicking
  it calls the domain-wide endpoint). **A real bug in this feature's
  own new code was caught by this same test run**: `hasLightEntity`
  was computed unconditionally (outside the `!unavailable` guard the
  rest of the widget's rendering already uses), so a test scenario
  where the entities fetch resolves successfully but with a body
  shaped unlike the real API contract crashed the whole component
  (`Cannot read properties of undefined (reading 'some')`) — caught by
  running the full suite, not just this feature's own new tests, since
  `DashboardPage.test.tsx`'s shared fetch stub is what triggered it.
  Fixed by guarding the array access (`(entitiesState.data ?? [])`)
  rather than relying on evaluation order between two independently-
  resolved pieces of state.
- Full backend suite: 1473 passed, 1 skipped (environment-specific,
  pre-existing), 9 failed — all 9 are the pre-existing, unrelated
  voice/audio-dependency baseline (`test_conversation_api.py`,
  `test_stt_api.py`, `test_tts_api.py`, `test_wake_word_api.py`,
  `test_stt_runtime.py`, `test_tts_runtime.py`, `test_voice_runtime.py`),
  confirmed identical to the baseline before this feature's changes.
  Full frontend suite: 372 passed, 0 failed.

## Manual QA

Performed against the repo's real dev backend and dashboard:

1. `GET /api/v1/intent/status` — confirmed
   `home_assistant_turn_on`/`home_assistant_turn_off` present alongside
   the five built-in intents.
2. `POST /api/v1/intent/route {"text": "turn on the kitchen light"}`
   with nothing configured — confirmed `recognized: true`,
   `intent: "home_assistant_turn_on"`, and the same "isn't configured"
   response `041`'s own REST endpoints return.
3. `POST /api/v1/intent/route {"text": "turn off the lights"}` — same
   fail-soft response for the domain-wide phrasing.
4. `POST /api/v1/intent/route {"text": "what time is it"}` — confirmed
   an unrelated, pre-existing built-in intent still routes correctly
   (no regression from adding two more handlers).
5. Loaded the real dashboard in a browser against the real backend —
   confirmed the Home Assistant widget still renders its unavailable
   message correctly with nothing configured (no "Turn off all lights"
   button shown, since no light entity exists to justify it), console
   and network log clean, every other widget unaffected.

All five steps confirmed the expected behavior end-to-end, not just via
the test suites.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — no new
  dependency at all.
- Dark and light themes: unaffected — the new button reuses the
  existing `AriaButton` component, same as every other widget control.
- No paid services required — satisfied unconditionally.
- Feature is independently testable, and **closes Phase 8** —
  `041_Home_Assistant` and `042_Device_Control` are both Done; no
  further Phase 8 features remain.

## Definition of Done

- `backend/app/core/plugins.py` (`Plugin.register_intents()`),
  `backend/app/main.py` (`_make_secret_encryptor_resolver`, the
  fail-soft plugin-intents registration loop),
  `plugins/home-assistant/intents.py`,
  `plugins/home-assistant/router.py` (`get_home_assistant_service()`),
  `plugins/home-assistant/plugin.py` (`register_intents()` override).
- `frontend-dashboard/src/api/useHomeAssistant.ts` (`turnOffAllLights`),
  `src/components/dashboard/HomeAssistantWidget.tsx` (the button); i18n
  keys added (English + Spanish).
- Backend tests: 25 new (3 core SDK + 17 plugin unit + 5 plugin
  integration), 2 pre-existing tests updated for new, correct behavior.
  Frontend tests: 4 new. `make lint && make test` green —
  `ruff`/`mypy`/`import-linter` (backend, including the explicit
  `plugins/` mypy pass 041 established), `eslint`/`tsc` (frontend),
  both test suites (full breakdown above).
- Manual QA performed against a real backend and browser (see above).
- `docs/SDS/08_Plugins/080_Home_Assistant.md` updated to cover the
  combined 041+042 scope. `docs/architecture/05_PLUGIN_SDK.md`'s
  "Plugin contract" code block updated with `register_intents()`, and a
  new "Learnings from 042_Device_Control" section added. `ROADMAP.md`'s
  Phase 8 entry updated — **closes Phase 8**. `CHANGELOG.md` updated.

## Sources

- `041_Home_Assistant`'s own "Non-goals" — the direct precedent
  (`on_startup()`/`on_shutdown()` having no `app.state` access,
  deliberately left unresolved and flagged as "the trigger to revisit")
  that this feature's SDK extension directly answers.
- `app/services/builtin_intents.py`'s resolver-callable pattern
  (`get_app_name`, `get_search_service`, `add_shopping_item`) — the
  direct structural template `register_intents()`'s own
  `register_intent`/`make_db_session`/`get_secret_encryptor` parameters
  follow.
- `010_Plugin_Framework`'s "No plugin-to-plugin dependency graph or
  communication" Non-goal — the direct reason this feature extends
  `041`'s plugin rather than building a second one.

## Git

Branch `feature/042-device-control` (on top of `feature/041-home-assistant`).
Conventional commits. `CHANGELOG.md` updated.
