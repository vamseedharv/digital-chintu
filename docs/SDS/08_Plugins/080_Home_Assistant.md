# 080 Home Assistant

Status: **implemented** — see
[docs/features/041_Home_Assistant.md](../../features/041_Home_Assistant.md)
for the full "why" writeup (SDK fix, API surface decision, Settings/Secrets
ownership decision, dashboard surface decision). This document is the
domain-area reference; the feature doc is the authoritative "why."

## Purpose

A plugin (`plugins/home-assistant/`) integrating a self-hosted Home
Assistant instance — list entities/states, call a service (e.g. turn a
light on/off) — via Home Assistant's own REST API. The first real plugin
built against `010_Plugin_Framework`'s extension point
([docs/architecture/05_PLUGIN_SDK.md](../../architecture/05_PLUGIN_SDK.md)).

## Context

`010_Plugin_Framework` defined the plugin contract and discovery
mechanism but shipped with no real plugin beyond the trivial
`plugins/hello-plugin/` reference. `041_Home_Assistant` is the first
feature to build a genuine multi-file plugin against that contract, and
in doing so surfaced (and fixed) a real gap in the SDK itself — see the
feature doc's "SDK fix" section and
`docs/architecture/05_PLUGIN_SDK.md`'s "Learnings from 041_Home_Assistant".

## User Stories

- As a household member with a self-hosted Home Assistant instance, I can
  see my entities' current state and toggle lights/switches from the
  Digital Chintu dashboard, without needing to open Home Assistant's own
  UI.
- As an operator without Home Assistant, the app works exactly as before
  — the widget shows a friendly "not connected" message and every other
  feature is unaffected.
- As a developer, this plugin is packaged entirely under
  `plugins/home-assistant/` — no core router file needed editing to add
  it, and it can be disabled via `ENABLED_PLUGINS` or removed by deleting
  the directory, without touching core code.

## Functional Requirements

See `041_Home_Assistant.md`'s own "Scope" and "APIs" sections.

## Non-functional Requirements

- Cross platform, no paid services — Home Assistant is self-hosted by
  the operator; `httpx` (the only new import) is already cross-platform.
- Optional/disableable: the app works fully with no Home Assistant
  instance configured — see `041`'s "Non-functional Requirements".

## UI

- Dark mode / light mode: unchanged — `HomeAssistantWidget` reuses the
  existing `WidgetCard`/`Text`/`AriaButton` components, same theming as
  every other dashboard widget.
- A dashboard tile (`components/dashboard/HomeAssistantWidget.tsx`)
  listing entities (friendly name + state), with a toggle button for
  light/switch domains only — other domains render read-only.
- A Settings page section: a plain "Home Assistant URL" text field and a
  write-only "Long-lived access token" field with Save/Clear, mirroring
  `023_Weather`'s own location + API-key section shape exactly.

## Backend

- Clean Architecture, Service Layer, Repository Layer — inside the
  plugin package itself: `domain.py` → `provider.py` → `service.py` →
  `router.py`, the plugin's own copy of the same layering discipline
  every core feature uses (a plugin has no persistence/domain-module
  extension point of its own — see `05_PLUGIN_SDK.md`'s "Trust model").
- No repository layer — no database table (see "Database" below).

## Database

None. Configuration is a Setting (`homeassistant_base_url`) plus a
Secret (`homeassistant_token`), both using this app's existing
persistence — no new table.

## APIs

See `041_Home_Assistant.md`'s own "APIs" table.

## WebSocket Events

None — deliberately REST-only. See `041`'s "API surface decision".

## Configuration

See `041_Home_Assistant.md`'s own "Configuration" table
(`HOMEASSISTANT_BASE_URL`, `HOMEASSISTANT_MAX_ENTITIES`,
`HOMEASSISTANT_TIMEOUT_SECONDS`, plus the DB-backed
`homeassistant_base_url` Setting and `homeassistant_token` Secret).

## Testing

51 new backend tests (unit + integration, including core plugin-framework
coverage for the SDK fix), 15 new frontend tests. See `041_Home_Assistant.md`'s
own "Testing" section for the full breakdown.

## Manual QA

See `041_Home_Assistant.md`'s own "Manual QA" — performed against the
real dev backend and dashboard, including a real (unconfigured)
fail-soft check through the actual browser network log.

## Claude Code Prompt

See [docs/features/041_Home_Assistant.md](../../features/041_Home_Assistant.md)
for the original brief.

## Definition of Done

See `041_Home_Assistant.md`'s own "Definition of Done" section.
