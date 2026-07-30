# 071 Android

Status: **implemented** — see
[docs/features/039_Android_App.md](../../features/039_Android_App.md)
for the full precondition/decision/scope writeup and
[frontend-mobile/README.md](../../../frontend-mobile/README.md) for setup/run/test
commands. This document is the domain-area reference; the feature doc is
the authoritative "why."

## Purpose

The first mobile client, consuming [038_Mobile_API](../../features/038_Mobile_API.md)'s
REST contract. Covers the Dashboard (007) and the Phase 4 productivity
set that existed when this was built: Reminders (017), Alarms (018),
Todos (019), Shopping List (020), Notes (021), Google Calendar (022,
read-only).

## Context

`frontend-mobile/` was a placeholder directory since `001_Project_Setup`;
the native-vs-React-Native framework decision was explicitly deferred to
this feature (`039_Android_App`'s own precondition). Resolved: React
Native (TypeScript), bare `@react-native-community/cli` — see
`frontend-mobile/README.md`'s "Framework decision" for the full
evaluation against cross-platform/no-paid-services/offline-first.

## User Stories

- As a household member away from the dashboard, I can view and manage
  reminders, alarms, todos, shopping list items, and notes from my phone.
- As a household member, I can see upcoming Google Calendar events and
  create a reminder for one with a single tap, the same "Remind me"
  shortcut the web dashboard's `CalendarWidget` offers.
- As a developer, the mobile app fails soft (a clear "can't reach the
  server" state) rather than crashing when the backend is unreachable —
  the same discipline this app's own backend features use for optional
  dependencies.

## Functional Requirements

1. `src/screens/HomeScreen.tsx` — greeting (app name from `/health`),
   backend reachability status, navigation into each resource area.
2. `src/screens/{Reminders,Alarms,Todos,ShoppingList,Notes,Calendar}Screen.tsx` —
   one screen per resource, each backed by its own `src/hooks/use*.ts`
   and `src/api/*.ts` module.
3. `src/api/client.ts` — a single typed fetch wrapper every resource
   module builds on; `src/config.ts` for the device-reachable API base
   URL.
4. React Navigation native-stack shell (`src/navigation/`).

## Non-functional Requirements

- No paid services: bare RN CLI, no Expo/EAS dependency, no Play
  Store-specific service required for any of the above.
- Offline-first where practical: every screen's data hook distinguishes
  "loading," "loaded," and "unreachable" states rather than only handling
  the happy path, so a temporarily unreachable backend degrades to a
  visible, non-crashing state.
- Does not require the admin bearer-token auth `038_Mobile_API` added —
  none of the endpoints this client consumes are behind
  `require_admin_session`.

## UI

- Dark mode / light mode, following the device's own color scheme
  (`useColorScheme`), mirroring the dashboard's own dark/light support
  with mobile's own idiom (OS-driven, not a manual toggle).
- Native platform components throughout (no WebView) — accessible via
  the same platform screen-reader support every RN core component
  already provides.

## Backend

None — this feature is client-only, consuming `038_Mobile_API`'s
already-shipped contract unmodified. See that feature's own "Backend
Design" for the server side.

## Database

None — no server-side schema change. Client-side, no local persistence
beyond React state in this initial scaffold (see feature doc's
"Non-goals" for what a later offline-cache feature would add).

## APIs

Consumes, read/write: `GET /health`, `GET/POST/PATCH/DELETE /reminders[/{id}]`,
`GET/POST/PATCH/DELETE /alarms[/{id}]`, `GET/POST/PATCH/DELETE /todos[/{id}]`,
`GET/POST/PATCH/DELETE /shopping-list[/{id}]`, `GET/POST/PATCH/DELETE /notes[/{id}]`,
`GET /calendar/status`, `GET /calendar/events`. See each endpoint's own
module under `backend/app/api/v1/endpoints/` for exact request/response
shapes — unchanged by this feature.

## WebSocket Events

None consumed yet — `/ws/notifications` remains dashboard-only for now
(see feature doc's "Non-goals"); this client polls/refetches after each
mutation, the same pattern `019_Todo`'s own dashboard widget uses.

## Configuration

`API_BASE_URL` (`.env`, `src/config.ts`) — the only runtime configuration
this client has; see `frontend-mobile/README.md`'s "Setup" for the
emulator-vs-physical-device addressing note.

## Testing

Unit + integration (Jest + React Native Testing Library) — see the
feature doc's own "Testing" section for exact counts. No E2E (Playwright
targets browsers, not a native app; out of scope here, same as it always
has been for `frontend-dashboard`'s own non-browser concerns).

## Manual QA

See the feature doc's own "Manual QA" section — built and run against a
real Android emulator/device, backend endpoints exercised end-to-end.

## Claude Code Prompt

See [docs/features/039_Android_App.md](../../features/039_Android_App.md)
for the original brief.

## Definition of Done

See the feature doc's own "Definition of Done" section.
