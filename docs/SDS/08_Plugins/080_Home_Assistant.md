# 080 Home Assistant

Status: **implemented** — see
[docs/features/041_Home_Assistant.md](../../features/041_Home_Assistant.md)
(REST integration, dashboard entity list/toggle) and
[docs/features/042_Device_Control.md](../../features/042_Device_Control.md)
(voice control via `015_Intent_Router`, "Turn off all lights") for the
full "why" writeups. This document is the domain-area reference for the
combined scope of both features; the feature docs are the authoritative
"why."

## Purpose

A plugin (`plugins/home-assistant/`) integrating a self-hosted Home
Assistant instance — list entities/states, call a service (e.g. turn a
light on/off), by REST, by voice, or from the dashboard. The first real
plugin built against `010_Plugin_Framework`'s extension point
([docs/architecture/05_PLUGIN_SDK.md](../../architecture/05_PLUGIN_SDK.md)),
and — since `042` — the first plugin to contribute
`015_Intent_Router` handlers via `Plugin.register_intents()`.

## Context

`010_Plugin_Framework` defined the plugin contract and discovery
mechanism but shipped with no real plugin beyond the trivial
`plugins/hello-plugin/` reference. `041_Home_Assistant` was the first
feature to build a genuine multi-file plugin against that contract,
surfacing (and fixing) a real gap in the SDK — see that feature doc's
"SDK fix" section. `042_Device_Control` extended the same plugin rather
than building a second one (`010`'s SDK has no plugin-to-plugin
dependency mechanism — see `042`'s own "Architecture decision"),
surfacing a second real SDK gap: no way for a plugin to reach
`app.state.intent_router_service` from inside it, closed by a new
`Plugin.register_intents()` hook. Both gaps, and everything else learned
building against this contract for real, are recorded in
`docs/architecture/05_PLUGIN_SDK.md`'s "Learnings" sections.

## User Stories

- As a household member with a self-hosted Home Assistant instance, I can
  see my entities' current state and toggle lights/switches from the
  Digital Chintu dashboard, or say "turn on the kitchen light" / "turn
  off the lights" out loud, without needing to open Home Assistant's own
  UI.
- As an operator without Home Assistant, the app works exactly as before
  — the widget shows a friendly "not connected" message, the same
  message is spoken back for a voice command, and every other feature is
  unaffected.
- As a developer, this plugin is packaged entirely under
  `plugins/home-assistant/` — no core router file needed editing to add
  it, its voice intents are contributed through the same discovery/
  registration mechanism as its REST router, and it can be disabled via
  `ENABLED_PLUGINS` or removed by deleting the directory, without
  touching core code.

## Functional Requirements

See `041_Home_Assistant.md`'s own "Scope"/"APIs" and
`042_Device_Control.md`'s own "Scope" sections.

## Non-functional Requirements

- Cross platform, no paid services — Home Assistant is self-hosted by
  the operator; `httpx` (041) is already cross-platform; `042` added no
  new dependency at all.
- Optional/disableable: the app works fully with no Home Assistant
  instance configured, and — separately — with the plugin itself absent
  or disabled (`ENABLED_PLUGINS`), in which case its voice intents
  simply aren't registered at all, falling through to the generic "I
  didn't understand that." See both features' own "Non-functional
  Requirements".

## UI

- Dark mode / light mode: unchanged — `HomeAssistantWidget` reuses the
  existing `WidgetCard`/`Text`/`AriaButton` components, same theming as
  every other dashboard widget.
- A dashboard tile (`components/dashboard/HomeAssistantWidget.tsx`)
  listing entities (friendly name + state), a toggle button for
  light/switch domains, and (042) a "Turn off all lights" bulk-action
  button shown whenever at least one `light` entity exists.
- A Settings page section: a plain "Home Assistant URL" text field and a
  write-only "Long-lived access token" field with Save/Clear, mirroring
  `023_Weather`'s own location + API-key section shape exactly.

## Backend

- Clean Architecture, Service Layer, Repository Layer — inside the
  plugin package itself: `domain.py` → `provider.py` → `service.py` →
  `router.py` (041), plus `intents.py` (042) as a sibling module
  reusing `service.py`'s same `HomeAssistantService` — the plugin's own
  copy of the same layering discipline every core feature uses (a
  plugin has no persistence/domain-module extension point of its own —
  see `05_PLUGIN_SDK.md`'s "Trust model").
- No repository layer — no database table (see "Database" below).
- `plugin.py`'s `HomeAssistantPlugin` implements both `router()` (041)
  and `register_intents()` (042) — the plugin's two extension points
  into core, mounted/called at `create_app()` time.

## Database

None. Configuration is a Setting (`homeassistant_base_url`) plus a
Secret (`homeassistant_token`), both using this app's existing
persistence — no new table from either feature.

## APIs

See `041_Home_Assistant.md`'s own "APIs" table — unchanged by `042`,
which adds no new REST endpoints (voice control reuses the existing
service-call endpoint's own "no `entity_id`" convention). `042` extends
the existing `015_Intent_Router` endpoints
(`POST /api/v1/intent/route`, `GET /api/v1/intent/status`) to recognize
two new intents when this plugin is enabled — see `042`'s own "APIs".

## WebSocket Events

None — deliberately REST-only (041's own "API surface decision"); voice
routing reuses `015`'s existing event-bus path, not a new socket (042).

## Configuration

See `041_Home_Assistant.md`'s own "Configuration" table
(`HOMEASSISTANT_BASE_URL`, `HOMEASSISTANT_MAX_ENTITIES`,
`HOMEASSISTANT_TIMEOUT_SECONDS`, plus the DB-backed
`homeassistant_base_url` Setting and `homeassistant_token` Secret) —
unchanged by `042`.

## Testing

`041`: 51 backend tests, 15 frontend tests. `042`: 25 backend tests
(including 3 core `Plugin.register_intents()` SDK tests), 4 frontend
tests, plus 2 pre-existing `015_Intent_Router` tests updated for newly-
correct behavior. See each feature doc's own "Testing" section for the
full breakdown.

## Manual QA

See `041_Home_Assistant.md`'s and `042_Device_Control.md`'s own "Manual
QA" sections — both performed against the real dev backend and
dashboard, including real (unconfigured) fail-soft checks through the
actual browser network log and `curl` against `/api/v1/intent/route`.

## Claude Code Prompt

See [docs/features/041_Home_Assistant.md](../../features/041_Home_Assistant.md)
and [docs/features/042_Device_Control.md](../../features/042_Device_Control.md)
for the original briefs.

## Definition of Done

See each feature doc's own "Definition of Done" section.
