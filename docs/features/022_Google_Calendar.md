# 022 Google Calendar

## Status: Done

Read-only calendar integration — upcoming events from a user's Google
Calendar, surfaced on the Dashboard and usable by `017_Reminders` for
event-based reminders. Closes Phase 4 (Productivity), after
`017_Reminders`/`018_Alarms`/`019_Todo`/`020_Shopping_List`/`021_Notes`.

## Precondition check (stated explicitly, per the brief's own precondition)

The brief flagged, up front, that this is the first feature needing OAuth
against a third-party provider, and that `BACKLOG.md`'s "Security"
section already tracks *"Decide a secrets-management story before Phase 5
(Media & Info) integrations need API keys/OAuth tokens — plain `.env`
won't be appropriate for multi-user or shared deployments."* If this
feature genuinely needed OAuth token storage, that requirement would have
arrived one phase early, and the brief was explicit: don't solve it with
an ad hoc mechanism — either bring the secrets-story decision forward
explicitly, or scope this feature to avoid needing OAuth token storage
entirely, and record which path was taken and why.

**Path taken: scope to Google Calendar's own read-only ICS "secret
address" feed, avoiding OAuth entirely — not bringing the secrets-story
decision forward.**

Google Calendar has always offered, per-calendar, a "Secret address in
iCal format" (found under a calendar's own Settings page in the Google
Calendar UI) — a plain HTTPS URL that serves that calendar's events in
standard iCalendar (RFC 5545) format. It requires no OAuth client
registration, no user sign-in flow inside this app, no access token, and
no refresh token:

- **Read-only by construction** — the feed only ever serves events; there
  is no write path, so nothing here could accidentally push changes back
  to a user's real calendar.
- **Revocable by the user, not by this app** — regenerating the secret
  address (a button in Google Calendar's own UI) immediately invalidates
  the old URL. This app never needs a "disconnect"/"revoke" flow of its
  own; clearing the setting is enough.
- **Meaningfully less sensitive than an OAuth token.** An OAuth access/
  refresh token pair grants ongoing, revocable-only-via-Google-account-
  settings API access on the user's behalf, typically scoped broader than
  "read this one calendar," and needs a refresh flow to survive expiry.
  The ICS URL is scoped to exactly one calendar, read-only, and needs no
  refresh — this asymmetry is *why* it's reasonable to store it as a
  plain Setting rather than requiring the same secrets-management rigor a
  real OAuth token would need.

**Consequence for storage:** the ICS URL is treated as a regular,
DB-overridable Setting (`google_calendar_ics_url`), reusing
`008_Settings`'s existing mechanism exactly like `031_Voice_Settings` did
for the voice pipeline's settings — not a new secrets store, not
encryption at rest, not a vault. This is a deliberate, narrower claim than
"secrets management is solved": it's solved *for this specific,
lower-sensitivity credential shape*, and `BACKLOG.md`'s "before Phase 5"
item remains open and unresolved for whatever Phase 5 integrations
(`025_Spotify`, real OAuth-based providers) actually need — see this
feature's own BACKLOG.md annotation.

## Objective

Give the assistant a working, read-only view of a user's upcoming Google
Calendar events — visible on the Dashboard, and one click away from
becoming a `017_Reminders` reminder — without this codebase needing to
solve OAuth token storage a phase early.

## Scope

- Fetch and parse a configured ICS feed URL, expanding recurring events
  (RRULE) into concrete upcoming occurrences within a lookahead window.
- A REST API (`GET /api/v1/calendar/status`, `GET /api/v1/calendar/events`)
  and a real Dashboard `CalendarWidget` (upcoming events list, a
  "Remind me" button per event that creates a real `017_Reminders`
  reminder).
- A Settings-page field for the ICS feed URL, genuinely clearable back to
  "not configured" (a real, intentional `null`, not just "leave
  unchanged").
- Read-only only — no event creation/editing, no write path to Google
  Calendar at all (see "Non-goals").

## User Stories

- As a user, I paste my Google Calendar's secret iCal address into
  Settings and see my upcoming events on the Dashboard.
- As a user, I see recurring events (e.g. a weekly meeting) correctly
  expanded into their next several individual occurrences, not just the
  original series definition.
- As a user, I click "Remind me" on an event and get a real reminder at
  that event's start time, without leaving the Dashboard.
- As a user who hasn't configured a calendar feed, the Dashboard tile
  shows a friendly hint instead of an error, and everything else in the
  app works exactly as if this feature didn't exist.
- As a developer, every test in this feature runs against a fixture ICS
  feed or a fake provider — never a live Google Calendar call.

## Functional Requirements

1. `app/domain/calendar.py` — `CalendarEvent` (uid, title, start, end,
   all_day, location, description), `CalendarProviderError`,
   `CalendarProvider` (Protocol) — framework-independent, no
   httpx/icalendar/Pydantic coupling, mirroring `app/domain/search.py`'s
   shape.
2. `app/core/calendar/ics_provider.py` — `IcsCalendarProvider`: fetches
   the feed over HTTP (`httpx`, injectable `transport` for tests,
   `follow_redirects=True`), parses it with `icalendar`, and expands each
   `VEVENT`'s `RRULE` (if any) via `python-dateutil`'s `rrulestr` into
   concrete occurrences within the requested `[start, end)` window,
   honoring `EXDATE` exclusions and preserving each occurrence's original
   duration. A malformed individual event's `RRULE` is skipped (that one
   event, not the whole feed) rather than raising. All-day (`VALUE=DATE`)
   events are flagged (`all_day=True`) and span a full day; timed events
   are normalized to UTC. Events missing a `SUMMARY` fall back to a
   placeholder title ("Untitled event") rather than a blank one.
3. `app/services/calendar_service.py` — `CalendarService`: resolves the
   lookahead window (`now` to `now + lookahead_days`), delegates to the
   injected `CalendarProvider`, and raises a single `CalendarUnavailable`
   for every failure mode (no URL configured, a blank/whitespace-only
   URL, or the provider itself failing) — mirrors `SearchUnavailable`'s
   "always fails soft, one exception type for multiple underlying
   reasons" shape.
4. `google_calendar_ics_url` — a new DB-overridable Setting
   (`app/domain/settings.py`'s `SettingKey`, `EffectiveSettings`,
   `app/services/settings_service.py`'s `update_google_calendar_ics_url`,
   `app/repositories/settings_repository.py`'s new `delete()` method) —
   the first Setting needing genuine "clear it back to unset" semantics
   (see "Settings clearability" below).
5. `GET /api/v1/calendar/status`, `GET /api/v1/calendar/events` — see
   APIs.
6. `frontend-dashboard/src/components/dashboard/CalendarWidget.tsx` — a
   real Dashboard widget: upcoming events list, an unconfigured/failed
   hint, and a per-event "Remind me" button.
7. Settings page: a new "Calendar" section with the ICS URL field,
   extending the existing form's `model_fields_set`-based
   omitted-vs-explicit-null handling to a text field for the first time.

## Settings clearability

`google_calendar_ics_url` is the first Setting that needs genuine "clear
it back to unset" semantics — every prior Setting (`app_name`,
`default_theme`, `wake_word_model`, etc.) always has *some* valid value,
so `SettingsUpdate`'s existing convention ("omit the field to leave it
unchanged") never needed a way to represent "explicitly set this back to
nothing." A calendar feed is different: a user genuinely wants to
*disconnect* it, and `None` on this field is a real, intentional action,
not "don't touch this."

Resolved with the same `model_fields_set`-based technique already
established in `019_Todo`/`020_Shopping_List`/`021_Notes` for their own
clearable optional fields (e.g. a todo's `due_at`), applied to
`SettingsUpdate` for the first time:
`_google_calendar_ics_url_from_body(body)` checks
`"google_calendar_ics_url" in body.model_fields_set` to distinguish "the
key was sent" (even as `null`) from "the key was omitted." A new
`SettingsRepository.delete(key)` method — the first delete this
repository needed — removes the override row entirely, falling back to
the (always-`None`) env default.

## Non-goals

- **No OAuth, no Google API client, no write access to a user's real
  calendar** — see "Precondition check" above, the central decision of
  this feature. A future feature that genuinely needs write access (e.g.
  creating events from the assistant) would need to revisit this and
  very likely *would* need the Phase-5 secrets story `BACKLOG.md`
  already tracks — that's an explicit non-goal here, not an oversight.
- **No multi-calendar support** — one ICS URL, one Setting, same
  household-wide, no-per-user-scoping limitation every prior Phase 3/4
  Setting/table in this app already accepts.
- **No calendar-based voice intents** ("what's on my calendar today") —
  the brief didn't ask for voice wiring this time, unlike
  `020_Shopping_List`'s explicit instruction.
- **No caching/background refresh** — every `GET /api/v1/calendar/events`
  call fetches the feed fresh. Acceptable at this scale (a personal
  Dashboard, not a high-traffic service); revisit only if that stops
  being true.
- **No calendar write-back from a created reminder** — "Remind me"
  creates an independent `017_Reminders` reminder; it does not modify or
  link back to the source calendar event in any way.

## Non-functional Requirements

- Cross platform: `icalendar` and `python-dateutil` are pure Python, no
  native dependency; `httpx` already proven cross-platform via
  `034_Search`. Works on Raspberry Pi, Linux, Windows, and Docker
  unmodified.
- No paid subscriptions: Google Calendar's secret-address ICS feed
  requires no API key, no billing account, and no OAuth client
  registration — a user only needs a free Google account, which the
  brief's own constraint explicitly allows for an *optional* integration
  (never required for core functionality).
- Offline-first where practical: not applicable to live calendar fetch
  itself (inherently needs network to Google's servers), but its absence
  degrades gracefully — see "Fails soft" below.
- Fails soft: no configured URL, a blank/whitespace-only URL, an HTTP
  error, a malformed ICS body, or an individual event's malformed `RRULE`
  all resolve to a friendly outcome (a 503 with a clear message, or that
  one event silently skipped) — never an unhandled exception.
- Core functionality unaffected when disabled: verified against a real
  running backend that every other feature (Todo, Shopping List, Notes,
  Reminders, Alarms, Settings, health) works identically whether
  `google_calendar_ics_url` is set or not — see Manual QA.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as every
  other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: each event's "Remind me" button has a descriptive
  `aria-label` ("Remind me about '{title}'"); state changes use
  `role="alert"` only where a widget doesn't already have one competing
  for the same region (see `CalendarWidget.tsx`'s own comment on why it
  has no loading-state `role="status"`, unlike `SearchWidget`'s
  on-demand-submit one — this widget's initial fetch would otherwise
  collide with `HealthStatus`'s own mount-time `role="status"`).

## Backend Design

- `app/domain/calendar.py`: pure contract, no dependency on the rest of
  the app.
- `app/core/calendar/ics_provider.py`: the concrete adapter — the only
  module that imports `httpx`/`icalendar`/`dateutil`.
- `app/services/calendar_service.py`: validates the URL, resolves the
  lookahead window, delegates, and converts every failure mode to
  `CalendarUnavailable`.
- `app/api/v1/endpoints/calendar.py`: `GET /calendar/status` (whether a
  URL is *configured* — not a live fetch, mirrors `search.py`'s own
  status endpoint) and `GET /calendar/events` (the real fetch, `503` via
  `CalendarUnavailable`).
- `app/main.py`: constructs one `CalendarService` (wrapping one
  `IcsCalendarProvider`) once at startup, stored on `app.state` — same
  "resolve settings fresh per request, construct the stateless service
  once" split `034_Search`'s `SearchService` already established: the ICS
  URL itself is read fresh from `SettingsService.get_effective_settings()`
  on every `GET /calendar/events` call (since it's a DB-overridable
  Setting that can change between calls), while the service/provider
  pairing (which has no per-request state) is constructed once.

## Dependency decision

Two new backend dependencies, both chosen after a licensing check (this
repo's established discipline — see `013_Text_To_Speech`'s Piper
GPL-3.0 flag, `034_Search`'s SearXNG AGPL-3.0 analysis):

- **`icalendar` (BSD-licensed)** — parses `VEVENT` components from a
  fetched ICS feed. Pure Python, no native dependency, same "always a
  base dependency" tier as `httpx`.
- **`python-dateutil` (dual Apache-2.0/BSD-3-Clause)** — expands `RRULE`
  recurrence (RFC 5545) into concrete occurrences within a date window;
  `icalendar` itself only parses the raw `RRULE` property, it doesn't
  expand it. Deliberately **not** `recurring-ical-events` (the more
  turnkey option for this exact job) — that package is LGPL-3.0;
  `python-dateutil`'s own `rrule` module implements the same RFC 5545
  recurrence grammar directly and is permissively licensed, avoiding any
  copyleft question entirely.

## Database

None — `google_calendar_ics_url` is a Setting (the existing `settings`
table already has room for arbitrary string-keyed overrides), not a new
table. No Alembic migration needed for this feature, the same "no new
migration tooling" shape `016_Session_Memory`/`034_Search` already
established for settings-only or persistence-free features.

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/calendar/status` | — | `{"available": bool}` | Whether a feed URL is *configured* — not a live fetch. |
| `GET` | `/api/v1/calendar/events` | — | `{"events": [{"uid", "title", "start", "end", "all_day", "location", "description"}, ...]}` | `503` if no feed is configured or the feed fetch/parse fails. Events sorted by start time, truncated to `CALENDAR_MAX_EVENTS`. |

`Reminder` creation for "Remind me" reuses the existing
`POST /api/v1/reminders` endpoint directly — zero backend changes needed
for that integration.

## WebSocket Events

None — request/response only, same as `034_Search`.

## Configuration

- `google_calendar_ics_url` (Setting, DB-overridable via
  `GET`/`PATCH /api/v1/settings`; env default unset/`None`) — the feed
  URL itself. See "Settings clearability."
- `CALENDAR_LOOKAHEAD_DAYS` (env-only, default 14, 1-90) — how far ahead
  `GET /api/v1/calendar/events` looks.
- `CALENDAR_MAX_EVENTS` (env-only, default 10, 1-50) — result cap.
- `CALENDAR_TIMEOUT_SECONDS` (env-only, default 10.0, 1.0-30.0) — HTTP
  fetch timeout.

The lookahead/max-results/timeout knobs are deployment-wide tuning
parameters (like `034_Search`'s `SEARCH_MAX_RESULTS`/
`SEARCH_TIMEOUT_SECONDS`), not per-household preferences — only the feed
URL itself needed to be DB-overridable.

## Testing

- **Unit**: `test_ics_provider.py` (13 tests — single timed events,
  windowing, weekly recurrence expansion with `EXDATE` exclusion verified
  against exact occurrence math, all-day events, missing-summary
  fallback, malformed-`RRULE`-skips-just-that-event, HTTP error/network
  failure/malformed-body all raising `CalendarProviderError`, redirect
  following, sort-and-truncate), `test_calendar_service.py` (6 tests — a
  `_FakeProvider`, unconfigured/blank-URL/provider-failure raising
  `CalendarUnavailable`, lookahead/max-results forwarding, URL trimming),
  5 new tests in `test_settings_service.py` for
  `google_calendar_ics_url` (default, update, clear, blank rejection,
  overlength rejection). Frontend: `CalendarWidget.test.tsx` (title,
  unconfigured/failed hint, empty state, listing with location, "Remind
  me" creating a real reminder, reminder-creation failure).
- **Integration**: `test_calendar_api.py` (7 tests — status
  unconfigured/configured, events `503`-when-unconfigured, events from a
  fake-provider-backed `CalendarService` swapped onto `app.state`
  mirroring `test_search_api.py`'s exact pattern, empty list, provider
  failure `503`, OpenAPI schema coverage), 6 new tests + 6 modified
  full-shape assertions in `test_settings_api.py` for
  `google_calendar_ics_url` (default, set, persistence, clear-via-null,
  omit-leaves-unchanged, blank rejection). Frontend: `DashboardPage.test.tsx`/
  `App.test.tsx` (extended with a URL-aware `/calendar/events` stub and a
  Calendar-widget-renders assertion), `SettingsPage.test.tsx` (extended —
  populate, set, clear-via-blank-field).
- **E2E**: not added — no live Google Calendar call in any automated
  test, consistent with `034_Search`'s own choice not to add E2E coverage
  for an external-provider integration.

## Manual QA

1. With no feed configured, load the Dashboard — confirm the Calendar
   tile shows the "isn't connected yet" hint, and every other widget
   (Reminders, Alarms, To-do, Shopping list, Notes) works normally.
2. Check `GET /api/v1/calendar/status` directly — confirm
   `{"available": false}`.
3. Check `GET /api/v1/calendar/events` directly — confirm a `503` with a
   friendly `detail` message, not a stack trace.
4. Set a feed URL via the Settings page — confirm "Saved." and that the
   value persists across a reload.
5. Set the URL to an unreachable address — confirm `/calendar/status`
   flips to `{"available": true}` (configured) while `/calendar/events`
   still fails soft with a `503` (the feed itself is unreachable) — the
   Dashboard tile shows the same friendly hint either way, never a raw
   error.
6. Clear the field back to blank and save — confirm it round-trips back
   to `null` via `GET /api/v1/settings`, and the Dashboard tile returns to
   the unconfigured hint.
7. Confirm every other endpoint (`/health`, `/plugins`, `/todos`, etc.)
   is unaffected throughout steps 1-6.

Performed against a throwaway SQLite DB (fresh `alembic upgrade head`), a
scratch-port `uvicorn` instance, and a real browser session against the
Vite dev server — not just the automated test suite.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker.
- Dark and light themes supported (Calendar widget, Settings section).
- No paid services required — a free Google account is optional, never
  required for core functionality.
- Feature is independently testable, with the core app fully functional
  when this feature is unconfigured.

## Definition of Done

- `backend/app/domain/calendar.py`, `app/core/calendar/ics_provider.py`,
  `app/services/calendar_service.py`,
  `app/api/v1/endpoints/calendar.py` (registered in `router.py`),
  `app/main.py` (constructs `app.state.calendar_service`),
  `app/core/config.py` (four new settings), `app/domain/settings.py`/
  `app/services/settings_service.py`/
  `app/repositories/settings_repository.py`/
  `app/api/v1/endpoints/settings.py` (all extended for
  `google_calendar_ics_url`). `pyproject.toml` gained `icalendar`,
  `python-dateutil` (+ `types-python-dateutil` dev-only).
- `frontend-dashboard/src/api/calendar.ts`/`useCalendar.ts`,
  `components/dashboard/CalendarWidget.tsx`, wired into
  `DashboardPage.tsx` as a new tile; `SettingsPage.tsx` extended with a
  Calendar section; i18n keys added (English + Spanish).
- Backend tests: `test_ics_provider.py`, `test_calendar_service.py` (unit
  — 100% coverage on every new module), extended
  `test_settings_service.py`, `test_calendar_api.py` (integration),
  extended `test_settings_api.py` — full suite at 782 passed (the same 9
  pre-existing environment-dependent voice-extras failures already
  documented since `015`/`016`/`031`/`032`/`033`/`034`/`017`/`018`/`019`/
  `020`/`021` — not a regression introduced here). Frontend:
  `CalendarWidget.test.tsx`, extended `DashboardPage.test.tsx`/
  `App.test.tsx`/`SettingsPage.test.tsx` — full suite at 234 passed.
- `make lint && make test` green (backend `ruff`/`mypy`; frontend
  `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend and a real browser
  session — see Manual QA above.
- `docs/SDS/04_Productivity/044_Calendar.md` fleshed out. `ROADMAP.md`'s
  Phase 4 entry updated (`022` done, Phase 4 fully closed).
  `CHANGELOG.md` updated. `BACKLOG.md`'s secrets-management item
  annotated with this feature's precondition-check decision.
  `docs/architecture/06_SECURITY.md` unchanged in substance — this
  feature explicitly does not resolve the tracked secrets-management
  item (see "Precondition check"), so no revision was warranted there
  beyond what `BACKLOG.md` already notes.

## Sources

- `034_Search`'s own `SearchUnavailable`/`SearchProvider`/
  `SearxngSearchProvider` shape — the direct template for
  `CalendarUnavailable`/`CalendarProvider`/`IcsCalendarProvider`, and for
  the fail-soft, single-exception-type discipline.
- `031_Voice_Settings`' DB-overridable Setting mechanism — reused
  directly for `google_calendar_ics_url` rather than inventing a new
  secrets store.
- `019_Todo`/`020_Shopping_List`/`021_Notes`'s `X_provided`
  clearable-optional-field pattern — extended to `SettingsUpdate` for the
  first time.
- `BACKLOG.md`'s "Decide a secrets-management story before Phase 5" item
  — the direct source of this feature's central precondition decision.

## Git

Branch `feature/022-google-calendar` (on top of `feature/021-notes`).
Conventional commits. `CHANGELOG.md` updated. Not pushed.
