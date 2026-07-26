# 044 Calendar

Status: **implemented** — see
[docs/features/022_Google_Calendar.md](../../features/022_Google_Calendar.md)
for the full design rationale (the OAuth-vs-read-only-ICS precondition
decision, the licensing analysis for `icalendar`/`python-dateutil`, and
the `SettingsUpdate` clearability extension). This document is the
domain-area reference; the feature doc is the authoritative "why."

## Purpose

Give the assistant a read-only view of a user's upcoming Google Calendar
events — visible on the Dashboard, and one click away from becoming a
`017_Reminders` reminder — without needing OAuth token storage this
codebase hasn't built a secrets story for yet. Closes Phase 4
(Productivity).

## Context

Builds on `008_Settings`'s DB-override mechanism (reusing it exactly, the
same way `031_Voice_Settings` did) and on `017_Reminders`'s existing
`POST /api/v1/reminders` endpoint (the "Remind me" integration needs zero
backend changes — it's a direct REST call the Dashboard already knows how
to make). Deliberately independent of any OAuth/secrets-management work —
see the feature doc's "Precondition check" for why that tracked
`BACKLOG.md` item remains open after this feature, not resolved by it.

## User Stories

- As a user, I paste my Google Calendar's secret iCal address into
  Settings and see my upcoming events on the Dashboard.
- As a user, recurring events (e.g. a weekly meeting) show up as their
  next several individual occurrences, correctly expanded from the
  series' `RRULE`.
- As a user, I click "Remind me" on an event and get a real reminder at
  its start time.
- As an operator who hasn't configured a calendar feed, everything still
  boots and responds gracefully — no crash, no exception, no confusing
  error, and every other feature works exactly as before.
- As a developer, every test in this feature runs against a fixture ICS
  feed or a fake provider — never a live Google Calendar call.

## Functional Requirements

1. `app/domain/calendar.py` — `CalendarEvent`, `CalendarProviderError`,
   `CalendarProvider` (Protocol).
2. `app/core/calendar/ics_provider.py` — `IcsCalendarProvider`: fetches
   an ICS feed over HTTP, parses `VEVENT`s with `icalendar`, expands
   `RRULE` recurrence with `python-dateutil`'s `rrulestr` within the
   requested window, honoring `EXDATE`.
3. `app/services/calendar_service.py` — `CalendarService`: resolves the
   lookahead window, delegates, raises `CalendarUnavailable` for any
   failure mode (not configured, or the feed fetch/parse failed).
4. `google_calendar_ics_url` — a new DB-overridable Setting, genuinely
   clearable back to `null` (the first Setting needing that semantic —
   see the feature doc's "Settings clearability").
5. `GET /api/v1/calendar/status`, `GET /api/v1/calendar/events`.
6. `frontend-dashboard/src/components/dashboard/CalendarWidget.tsx` — a
   real Dashboard widget with a per-event "Remind me" button that calls
   the existing `POST /api/v1/reminders` directly.

## Non-functional Requirements

- Cross platform — `icalendar` (BSD) and `python-dateutil`
  (Apache-2.0/BSD-3-Clause) are pure Python, no native dependency; works
  on Raspberry Pi, Linux, Windows, and Docker unmodified.
- No paid subscriptions — Google Calendar's secret-address ICS feed needs
  no API key, no billing account, no OAuth client registration. A free
  Google account is optional, never required for core functionality.
- Offline-first where practical: not applicable to the live fetch itself,
  but its absence degrades gracefully.
- Fails soft: no configured URL, an HTTP error, a malformed feed, or one
  malformed recurring event all resolve to a friendly outcome, never an
  unhandled exception.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as every
  other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: each "Remind me" button has a descriptive `aria-label`;
  no competing `role="status"` region during the widget's initial fetch
  (see the feature doc's UI section for why).

## Backend

- FastAPI: `app/api/v1/endpoints/calendar.py`.
- Clean Architecture: `app/domain/calendar.py` -> `app/services/
  calendar_service.py` (-> `app/core/calendar/ics_provider.py`, the
  concrete adapter) -> consumed by `app/api/v1/endpoints/calendar.py`.
- Service Layer: `CalendarService`.
- Repository Layer: none — calendar events have no persistence; the one
  piece of state (the feed URL) lives in the existing `SettingsRepository`.

## Database

None. `google_calendar_ics_url` is a Setting, not a new table — see the
feature doc's own Database section.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/calendar/status` | — | `{"available": bool}` |
| `GET` | `/api/v1/calendar/events` | — | `{"events": [{"uid", "title", "start", "end", "all_day", "location", "description"}, ...]}` (`503` if unavailable) |

"Remind me" reuses the existing `POST /api/v1/reminders` directly — no
new endpoint for that integration.

## WebSocket Events

None — request/response only.

## Configuration

`google_calendar_ics_url` (Setting, DB-overridable, unset by default),
`CALENDAR_LOOKAHEAD_DAYS` (default 14), `CALENDAR_MAX_EVENTS` (default
10), `CALENDAR_TIMEOUT_SECONDS` (default 10.0) — the latter three
env-only, not DB-overridable. See the feature doc's Configuration
section.

## Testing

- **Unit**: `tests/unit/test_ics_provider.py`, `test_calendar_service.py`,
  extended `test_settings_service.py`. Frontend: `CalendarWidget.test.tsx`.
- **Integration**: `tests/integration/test_calendar_api.py`, extended
  `test_settings_api.py`. Frontend: `DashboardPage.test.tsx`/
  `App.test.tsx`/`SettingsPage.test.tsx` (extended).
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/022_Google_Calendar.md`'s own Manual QA checklist —
the same steps, not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/022_Google_Calendar.md`,
Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new backend
module), documented, and verified against a running dev backend and a
real browser session — see `docs/features/022_Google_Calendar.md`'s own
Definition of Done for the complete file list and verification results.
