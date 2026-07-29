# 030 Dynamic UI

## Status: Done

User-configurable dashboard layout — reorder, show, or hide any of the
14 Dashboard grid widgets (Reminders, Weather, News, etc.). Persisted via
`008_Settings`' existing DB-backed key/value mechanism, not a new
storage layer. Second Phase 6 (UI Depth) feature.

## Precondition check

The brief's precondition named two things: `007_Dashboard` (the widget
grid this feature makes configurable) and `029_Notifications`' extracted
design tokens. Both already existed and needed no changes of their own:
`007_Dashboard`'s `DashboardPage.tsx` widget grid and `WidgetCard` shell
are exactly what this feature reads a layout to filter/reorder, unchanged
in shape; `029`'s `floating-surface`/`--shadow-elevated` tokens weren't
needed here — this feature's own UI (a settings-page list, not a floating
overlay) reuses the existing `Card`/form primitives instead, the same way
`008_Settings`' own form already does. No new shared token was extracted
this time; see "Non-goals" for why.

`007_Dashboard`'s own doc explicitly deferred this exact feature: "A
server-driven layout... would require persistence and a notion of 'user'
that doesn't exist yet... Building that now would be speculative; revisit
once a real feature needs per-user customization" (see that doc's
"Backend Design" section). This feature is that revisit — and, per the
brief's own instruction, persists via the *existing* Settings mechanism
rather than introducing the "notion of user" `007` was actually waiting
on (see "Non-goals" — still no per-user layout, one household-wide
layout, the same limitation every other Setting in this app already
carries).

## Objective

Let a user rearrange or hide dashboard widgets to match what they
actually care about, without touching code — and have that choice
survive a reload, a restart, and (like every other Setting) apply
consistently regardless of which browser tab loads the dashboard next.

## Scope

- A `dashboard_layout` Setting: an ordered list of `{id, visible}` pairs
  covering all 14 Dashboard grid widgets, persisted via `008_Settings`'
  existing `settings` table (a new row, not a new table).
- `DashboardPage.tsx` renders the grid by filtering/ordering that list
  instead of a hardcoded widget sequence.
- A drag-to-reorder + show/hide editor on the Settings page.

## Non-goals

- No per-user layouts — one household-wide `dashboard_layout`, the same
  limitation `008_Settings`/`033_Context_Memory`/every reorderable list
  in this app already carries (`037_User_Profiles` is unstarted).
- No new widgets, and no changes to any individual widget's own content —
  this feature only touches *which* widgets appear and in what order,
  never what a widget itself renders.
- The Photo Frame side panel is out of scope — it already has its own
  `photo_frame_enabled` toggle (`008_Settings`/`ui/redo-1`) and isn't a
  grid tile (see `app/domain/dashboard_layout.py`'s own module comment
  for why it's excluded from `DASHBOARD_WIDGET_IDS`).
- No live cross-tab sync — saving a layout on one tab doesn't push it to
  another already-open tab, the same documented gap
  `008_Settings.md`'s own "Deliberately out of scope" section already
  carries for `app_name`/`default_theme` (no WebSocket event for this;
  `029_Notifications`' WS is for notifications, not settings changes).
- No new shared design token — this feature's own UI is a settings-page
  list (reusing `SettingsRow`'s existing "background/border on
  `oklch(...var(--aria-h1)...)`" styling), not a floating overlay, so
  `029`'s `floating-surface` token wasn't the right fit here; extracting
  *something* just to satisfy the brief's own "if this is the first
  feature that clearly needs them" phrasing would be inventing a need
  that doesn't actually exist for this particular UI.

## Architecture

### One Setting, not a new table

`dashboard_layout` follows the exact pattern
`tts_voice`/`weather_location`/`google_calendar_ics_url` already
established: a new `SettingKey`, stored as a plain string in the
existing generic `settings` key/value table (`app/db/models.py`'s
`SettingModel`), resolved through `SettingsService.get_effective_settings()`
alongside every other managed setting. The one difference from those
string/bool/enum settings: the stored value is JSON (`'[{"id": "health",
"visible": true}, ...]'`), encoded and decoded by
`app/domain/dashboard_layout.py`, not the repository (which stays
"plain key/value, no business rules", the same split every other
setting's storage already follows).

### Fail-soft and forward-compatible by construction

`parse_dashboard_layout()` (the read side) never raises: `None`,
malformed JSON, a non-list value, or an entry with an unrecognized shape
all degrade to `default_dashboard_layout()` (every widget, original
order, all visible) rather than breaking `GET /api/v1/settings` for the
rest of the app — a corrupt or hand-edited settings row must never take
down the whole endpoint. It's also forward-compatible in the specific
direction that matters for an evolving widget set: any *known* widget id
missing from a stored value (because it was saved before that widget
existed) is appended at the end, visible by default — a future feature
adding a 15th widget never silently disappears from an existing user's
already-saved layout. `validate_dashboard_layout()` (the write side)
rejects only two things — an unknown widget id, or a duplicate — and
deliberately does *not* require every widget to be present in a write,
since the same "fill in what's missing" reconciliation logic already
handles that on the next read, so there's exactly one place that
behavior lives.

### Frontend: filter-and-map, not a new state machine

`DashboardPage.tsx` already fetched settings (for `photo_frame_enabled`/
`wake_word_enabled`); this feature adds one more read
(`settingsState.data.dashboard_layout`) and replaces the hardcoded JSX
widget sequence with `dashboardLayout.filter(item =>
item.visible).map(item => renderWidget(item.id))` — `renderWidget` is a
plain `switch` mapping each known id to the exact same widget JSX that
was there before, so no widget's own props/behavior changed. While
settings are still loading (or failed to load), the grid falls back to
`DEFAULT_DASHBOARD_LAYOUT` (a frontend-side mirror of the backend's own
default) so the dashboard never renders empty — the same "fall back to a
sensible default while loading" posture `photoFrameEnabled`/
`wakeWordEnabled` already have for themselves on this page. A hidden
widget is filtered out of the array entirely (not rendered-but-hidden
via CSS), so it never mounts and never makes its own network calls — a
real resource saving, not just a visual one.

### The layout editor: framer-motion's `Reorder`, not a new dependency

`components/dashboard/DashboardLayoutSection.tsx` uses framer-motion's
own `Reorder.Group`/`Reorder.Item` (framer-motion is already a base
dependency — `Card`'s mount animation, `MotionConfig` at the app root)
rather than adding a dedicated drag-and-drop library for this one
control. Drag is scoped to a dedicated grip handle per row
(`dragListener={false}` + a per-row `useDragControls()`, Framer Motion's
own documented pattern for this), since each row also has an independent
visibility-toggle button that must keep receiving its own clicks. The
component is purely controlled (`value`/`onChange`) and wrapped in
`memo()` — `SettingsPage` re-renders on every keystroke of every *other*
draft field on that page, and reconciling 14 `Reorder.Item`s on each of
those unrelated re-renders was measurably slow enough to drop keystrokes
in interaction tests before memoizing (see "Errors and fixes" in this
feature's own commit history / the component's own code comment).
Nothing auto-saves on drag or toggle — like every other field on the
Settings page, a change only persists when the page's single Save button
is clicked, sent as part of the same one `PATCH /api/v1/settings` call.

## Functional Requirements

1. `app/domain/dashboard_layout.py` — `DASHBOARD_WIDGET_IDS` (the 14
   known widgets, in their original order), `DashboardWidgetLayoutItem`,
   `default_dashboard_layout()`, `validate_dashboard_layout()`,
   `parse_dashboard_layout()`, `serialize_dashboard_layout()`.
2. `app/domain/settings.py` — `SettingKey.DASHBOARD_LAYOUT`;
   `EffectiveSettings.dashboard_layout`.
3. `app/services/settings_service.py` — resolves `dashboard_layout` via
   `parse_dashboard_layout()`; `update_dashboard_layout()` validates then
   persists via `serialize_dashboard_layout()`.
4. `app/api/v1/endpoints/settings.py` — `DashboardLayoutItemBody`
   (`{id, visible}`); `SettingsResponse.dashboard_layout` (always the
   full, reconciled list); `SettingsUpdate.dashboard_layout` (optional,
   own `field_validator` rejecting an unknown/duplicate id — the API-
   layer half of the same check the service re-runs, defense in depth,
   the same two-layer validation pattern `017_Reminders`' `remind_at`
   already established).
5. `frontend-dashboard/src/dashboard/widgetLayout.ts` —
   `DASHBOARD_WIDGET_IDS`/`DEFAULT_DASHBOARD_LAYOUT`/`WIDGET_TITLE_KEY`
   (reusing each widget's own already-existing i18n title key, never a
   second copy of that string) /`isDashboardWidgetId`.
6. `routes/DashboardPage.tsx` — renders the grid from
   `dashboard_layout`, filtered by `visible`, in list order.
7. `components/dashboard/DashboardLayoutSection.tsx` — the drag/toggle
   editor, wired into `SettingsPage.tsx`'s existing draft-state/Save
   flow.

## Database

None — no new table, no migration. `dashboard_layout` is a new row in
the existing `settings` table (see "Architecture" above and
[03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md), which
needed no changes: `settings` was always a generic key/value store, and
this is simply one more key stored there, same as
`tts_voice`/`weather_location`/every DB-overridable setting already is).

## APIs

Extends the existing `GET`/`PATCH /api/v1/settings` — no new endpoint.

| Field | Type | Notes |
|---|---|---|
| `dashboard_layout` | `[{id: string, visible: bool}, ...]` | Always the full, reconciled 14-widget set, in display order, on `GET`. Optional on `PATCH` — omitted (or explicit `null`) leaves it unchanged, same as every other field; an unknown or duplicate `id` is rejected with `422`. |

## WebSocket Events

None — same as `008_Settings` itself; a layout change only needs to be
visible on the next fetch, not pushed live (see "Non-goals").

## Configuration

None — no new env var, no new Secret. `dashboard_layout` has no
env-driven default at all (unlike `tts_voice`/`weather_location`);
`parse_dashboard_layout(None)` already resolves to "every widget,
original order, all visible" on its own.

## Testing

- **Unit**: `test_dashboard_layout.py` (`default_dashboard_layout`,
  `validate_dashboard_layout` — accepts full/partial, rejects unknown/
  duplicate — `parse_dashboard_layout` — `None`/malformed JSON/non-list
  fall back to default, round-trips a valid stored value, appends
  missing known widgets, drops unknown/duplicate entries, defaults a
  missing `visible` key to `true` — and a serialize-then-parse round
  trip), extended `test_settings_service.py` (default resolution,
  update reflected in effective settings, reordering, unknown/duplicate
  rejection, a rejected update persists nothing). Frontend:
  `DashboardLayoutSection.test.tsx` (renders every widget via its real
  i18n title in order, correct visibility affordance per item, toggling
  one widget doesn't affect the others, each row's drag handle is
  labeled, an unrecognized widget id falls back to its raw id instead of
  crashing).
- **Integration** (extended `test_settings_api.py`): default layout on a
  fresh `GET`, hiding a widget, reordering, persistence across requests,
  omitting the field leaves it unchanged (including the explicit-`null`
  case), a partial submitted layout is completed with the missing
  widgets marked visible, unknown/duplicate id rejected with `422` and
  nothing persists. Frontend: extended `DashboardPage.test.tsx` (hides a
  widget marked not visible without affecting a sibling, renders
  widgets in the order `dashboard_layout` gives, falls back to the full
  default layout when settings fail to load — using a query that only
  resolves once the real settings response has landed, not the
  loading-state fallback, which also renders all 14 widgets and would
  otherwise let the assertion resolve prematurely), extended
  `SettingsPage.test.tsx` (loads a fetched layout into the editor, saves
  a toggled visibility as part of the normal save flow) and
  `App.test.tsx`/`ConversationPage.test.tsx` (settings mock updated so
  `dashboard_layout` is never `undefined` at runtime).
- **E2E** (`tests/e2e/dynamic-ui.spec.ts`): hides a widget through the
  real Settings page UI, confirms it disappears from the real dashboard,
  and confirms it's still hidden after a full page reload — proving the
  save-then-reload round trip through the real backend. Drag-reordering
  itself is covered at the unit level
  (`DashboardLayoutSection.test.tsx`) and was verified manually in a
  real browser (see Manual QA) rather than as a second E2E test: a
  synthetic mouse-event drag sequence against Framer Motion's own
  pointer-based drag-start threshold proved too timing-sensitive to keep
  as a reliable, non-flaky assertion — a known hard problem combining
  Playwright's mouse API with Framer Motion's drag detection, not a gap
  in the feature itself.

## Manual QA

1. Open Settings — confirm the "Dashboard layout" section lists all 14
   widgets, each with its real title, a drag handle, and a visibility
   toggle.
2. Click a widget's visibility toggle — confirm it switches between
   "Hide"/"Show" affordances without affecting any other row.
3. Drag a widget to a new position via its grip handle — confirm the
   list reorders live.
4. Click Save — confirm the "Saved." confirmation appears.
5. Navigate to the Dashboard — confirm the widget grid reflects both the
   hidden widget (absent) and the new order.
6. Reload the Dashboard — confirm the layout persists (a real saved
   setting, not client-only state).
7. Restart the backend — confirm the layout is still there afterward
   (durable, same `settings` table every other Setting already proves
   this for).
8. Toggle dark/light mode on the Settings page — confirm the layout
   editor's rows theme correctly in both.

Verified against a running dev backend + browser session (steps 1-6, 8)
and the automated E2E test (steps 1-2, 4-6's show/hide + persistence
path). Step 3 (drag reorder) was verified live in a real browser session
(a widget's row visibly moved on drag) in addition to the automated unit
coverage, rather than via an automated E2E assertion — see "Testing"
above for why. Step 7 (restart) was verified by code inspection (this is
a row in the same `settings` table `008_Settings`' own Manual QA already
proved persists across a restart) rather than a fresh live restart in
this pass.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — no new dependency
  of any kind (framer-motion was already in use).
- Dark and light themes supported (the layout editor reuses
  `SettingsRow`'s existing `var(--aria-*)`-based styling, unchanged).
- No paid services required.
- Feature is independently testable — every backend test runs against a
  fake repository/session; the frontend editor is tested as a pure
  controlled component, no real settings fetch needed.

## Definition of Done

- Backend: `app/domain/dashboard_layout.py` (new), `app/domain/settings.py`
  (extended), `app/services/settings_service.py` (extended),
  `app/api/v1/endpoints/settings.py` (extended) — no `app/main.py` or
  `app/api/v1/deps.py` changes needed (this feature adds no new
  dependency-injected service, only extends the existing
  `SettingsService`).
- Frontend: `src/dashboard/widgetLayout.ts`,
  `src/components/dashboard/DashboardLayoutSection.tsx`, extended
  `src/api/settings.ts`/`src/routes/DashboardPage.tsx`/
  `src/routes/SettingsPage.tsx`, i18n keys added (English + Spanish).
- Backend tests: 100% coverage on every new/modified module; full suite
  green (same pre-existing environment-dependent voice-extras failures
  already documented since earlier phases, unrelated to this feature).
  Frontend: full suite green (52 files, 325 tests).
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend + browser (see
  Manual QA above for exactly which steps were verified live vs. by
  code inspection, and why).
- `docs/SDS/01_UI/012_Dashboard.md` and `013_Settings.md` updated to
  reflect the now-configurable grid. `ROADMAP.md`'s Phase 6 updated.
  `CHANGELOG.md` updated.

## Sources

- This repo's own `007_Dashboard`/`008_Settings` precedent — the
  primary source: `007`'s own "Backend Design" section is what explicitly
  scoped this feature out originally and named the exact precondition
  ("persistence and a notion of user") this feature resolves via the
  *existing* mechanism rather than a new one; `008`'s
  repository/service split, generic key/value storage, and
  `model_fields_set`-based partial-update pattern are what
  `dashboard_layout` reuses directly, unmodified. `029_Notifications`'
  own "first extracted shared design tokens" framing is why this
  feature's own doc explicitly reasons through — and declines — a
  second token extraction, rather than silently skipping the question.

## Git

Branch `feature/030-dynamic-ui` (on top of `feature/029-notifications`).
Conventional commits. CHANGELOG updated.
