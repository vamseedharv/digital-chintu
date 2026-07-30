# 039 Android App

## Status: Done

The first mobile client — React Native (TypeScript), consuming
`038_Mobile_API`'s already-shipped contract. Covers the Dashboard (007)
and the full Phase 4 productivity set that existed when this was built:
Reminders (017), Alarms (018), Todos (019), Shopping List (020), Notes
(021), Google Calendar (022, read-only). First Phase 7 feature to
actually build a client (`038_Mobile_API` only defined the contract).

## Precondition check

The brief's own precondition: `frontend-mobile/`'s native-vs-React-Native
framework decision must be resolved here, explicitly, before any app code
is written — not by drifting into an implementation choice. Confirmed
this was still genuinely open: `frontend-mobile/README.md` was an
unfilled placeholder (see its git history back to `001_Project_Setup`),
`docs/SDS/07_Clients/071_Android.md` was still a template stub, and no
framework choice existed anywhere in the repo. Resolved and recorded in
`frontend-mobile/README.md`'s own "Framework decision" section before any
`src/` code was written — see that file for the full evaluation. Short
version: **React Native, TypeScript, bare `@react-native-community/cli`**
— not native Kotlin/Jetpack Compose, not Expo.

The evaluation weighed the three recurring constraints named in the
brief:

- **Cross-platform where relevant**: read as this app's own
  `docs/Foundation/01_Project_Vision.md` plan ("Android (iOS later)"),
  not the backend's Pi/Linux/Windows/Docker constraint, which doesn't
  apply to a client framework choice. Native Kotlin is Android-only; React
  Native is one TypeScript codebase already positioned for both.
- **No paid services required**: true of both options for the running
  app, but Expo's natural path (EAS cloud builds) is a paid-tiered SaaS
  once past a small free tier — the bare CLI builds entirely on-machine
  (local Android SDK + Gradle), keeping "no paid services" true of the
  *build pipeline* too, not just runtime behavior.
- **Offline-first where practical**: a wash — both frameworks reach the
  same platform-native local storage underneath. Not a deciding factor.

Two more factors tipped the decision concretely:

- **Existing stack fit**: `frontend-dashboard` is already React 19 +
  TypeScript + strict ESLint/Prettier. React Native shares the exact
  component/hooks model and language, so this app's own established
  patterns (typed API client modules, `use*` data hooks, function
  components) transfer directly rather than introducing a second UI
  paradigm to maintain in parallel.
- **`038_Mobile_API`'s own written trigger**: that feature's
  "Casing/client-generation decision" explicitly deferred adopting an
  OpenAPI-generated TypeScript client (and giving `shared/` real content)
  until `039` was confirmed to be a TypeScript-capable framework. This
  *is* that confirmation — see `DEPENDENCY_GRAPH.md`'s updated note below.

## Scope

- `frontend-mobile/` scaffolded via `@react-native-community/cli` (RN
  0.86.2, React 19.2.3, TypeScript), package renamed to `frontend-mobile`
  to match this repo's naming convention, `applicationId`/namespace
  `com.digitalchintu.mobile`, app display name "Digital Chintu" (the
  product name — distinct from the runtime-configurable assistant name
  shown inside the app, e.g. on the Home screen's greeting).
- `src/api/`: a shared typed fetch client (`client.ts`, `ApiError` with
  `status === 0` distinguishing "server unreachable" from a real HTTP
  error) plus one module per resource (`health`, `reminders`, `alarms`,
  `todos`, `shopping`, `notes`, `calendar`) — hand-copied `snake_case`
  TypeScript interfaces, matching the dashboard's own convention (see
  "Casing" below).
- `src/hooks/`: `useApiResource` (shared loading/ready/error/unreachable
  state machine) plus one `use*` hook per resource layering
  create/update/delete + refetch on top of it.
- `src/navigation/`: a React Navigation native-stack shell — Home plus
  one screen per resource.
- `src/screens/`: `HomeScreen` (greeting using the live `app_name` from
  `GET /health`, a reachability indicator, and a nav grid into every
  other screen), `RemindersScreen`, `AlarmsScreen`, `TodosScreen`,
  `ShoppingListScreen`, `NotesScreen` (with live search), `CalendarScreen`
  (read-only, a "Remind me" button per event reusing
  `POST /api/v1/reminders` directly — the same shortcut the dashboard's
  own `CalendarWidget` uses).
- `src/components/`: shared presentational pieces (`Screen`, `ListRow`,
  `StateViews`, `TextField`, `PrimaryButton`) so every screen follows the
  same loading/empty/error/list pattern instead of six bespoke ones.
- `src/theme/`: light/dark color palettes driven by `useColorScheme()`
  (OS-level dark mode, not a manual in-app toggle — the mobile-native
  idiom, distinct from the dashboard's own manual theme switch).
- Unit + integration tests (Jest + React Native Testing Library) for the
  API client, the shared resource hook, and every screen.
- `Makefile`'s `lint`/`format`/`test` targets extended with a
  `frontend-mobile` step alongside the existing `backend`/
  `frontend-dashboard` ones.

## Non-goals (Scope decision)

- **No generated/shared TypeScript client.** `038_Mobile_API` deferred
  this until `039` was confirmed to be a TypeScript-capable framework —
  this feature *is* that confirmation, but generating the client and
  populating `shared/` is deliberately separate follow-up work, not
  bundled into the same change that resolves the framework question
  itself (see "Casing" below for the full reasoning).
- **No push-notification delivery.** `038`'s `push_devices` registry has
  no consumer here — this app never calls
  `POST /api/v1/notifications/devices`. Registering this app's own
  device token is real future work (needs FCM, which this feature
  deliberately doesn't pull in — "no paid Play Store-specific services
  required for core functionality" per the brief's own constraint, and
  every screen in scope already works over plain REST with zero push
  dependency).
- **No native date/time picker.** `remind_at`/`due_at`/`time_of_day`
  fields are plain text inputs with an inline ISO-8601 format hint, not
  `@react-native-community/datetimepicker` or an equivalent native
  module. A real picker is natural, obvious follow-up work; adding a new
  native dependency in the same change that first proves the native
  build toolchain works end-to-end would have conflated two separate
  risks. The backend's own validation (`422` for a missing timezone
  offset) is the safety net either way.
- **No offline cache / local persistence.** Every screen's `useApiResource`
  distinguishes "unreachable" from "loading"/"ready" (offline-first in
  the sense of *degrading visibly* rather than crashing), but nothing is
  cached locally for true offline reads — out of scope per "do not
  implement future features."
- **No iOS build configuration.** The RN CLI template generates an
  `ios/` stub (a side benefit of the framework choice, not scoped work
  here); it is unbuilt and unconfigured. iOS itself isn't a scheduled
  feature yet.
- **No admin-panel screens.** `048_Admin_Panel`'s bearer-token auth
  (added in `038` specifically for a mobile client) isn't consumed here —
  the brief scoped this feature to Dashboard + Phase 4 productivity,
  none of which sit behind `require_admin_session`. Wiring the admin
  panel into a mobile client, if ever wanted, is separate scope.

## Casing/client-generation decision, revisited

`038_Mobile_API` wrote down the exact trigger for reconsidering
`snake_case` JSON vs. a generated TypeScript client: "once `039` is
confirmed to use a TypeScript-capable framework." That's now true. This
feature still keeps hand-copied `snake_case` interfaces (see every module
under `src/api/`) rather than introducing codegen tooling in the same
change, for one concrete reason: doing so now would conflate "does the
Android app work at all" (the actual deliverable here, including a real,
verified native build) with "should this app's build pipeline depend on
a codegen step" (a separate, lower-stakes tooling decision). The API
surface is small enough (seven resource modules, all mirrored 1:1 from
the backend's own Pydantic models) that hand-copying cost less than
standing up and debugging a new codegen pipeline inside this same
change. `shared/` remains reserved but empty — generating a client into
it from `/openapi.json` and having both `frontend-dashboard` and
`frontend-mobile` consume it is real, concrete follow-up work, now
genuinely unblocked (React Native confirmed) rather than hypothetical.

## Non-functional Requirements

- No paid services: bare RN CLI (not Expo/EAS), no Play Store-specific
  service anywhere in scope — every screen works entirely against the
  self-hosted backend over plain HTTP.
- Offline-first where practical: every data hook surfaces "server
  unreachable" as a distinct, retryable state (`ErrorView` with a Retry
  button) rather than an unhandled crash or an indefinite spinner.
- Dark mode / light mode: driven by the OS's own color scheme
  (`useColorScheme`), not a manual toggle — the platform-native
  convention for a mobile client, as opposed to the dashboard's own
  in-app switch.
- Does not require `038`'s bearer-token admin auth — none of the
  endpoints this client consumes sit behind `require_admin_session`.
- Must not break the existing dashboard or backend: zero backend files
  touched by this feature; confirmed via the full backend test suite
  (below) still green.

## Backend Design

None — client-only feature, consuming `038_Mobile_API`'s contract
unmodified. Zero files under `backend/` touched.

## Database

None — no server-side schema change.

## APIs

Consumed, unmodified: `GET /health`; `GET/POST/PATCH/DELETE /reminders[/{id}]`;
`GET/POST/PATCH/DELETE /alarms[/{id}]`; `GET/POST/PATCH/DELETE /todos[/{id}]`;
`GET/POST/PATCH/DELETE /shopping-list[/{id}]`; `GET/POST/PATCH/DELETE /notes[/{id}]`
(including `?q=` search); `GET /calendar/status`, `GET /calendar/events`.
See `backend/app/api/v1/endpoints/{reminders,alarms,todos,shopping,notes,calendar,health}.py`
for exact request/response shapes — none changed by this feature.

## WebSocket Events

None consumed. `/ws/notifications` remains dashboard-only for now; this
client refetches after each mutation instead (the same pattern
`019_Todo`'s own dashboard widget already uses).

## Configuration

`API_BASE_URL` (`frontend-mobile/.env`, read via `react-native-dotenv`
into `src/config.ts`) — the only runtime configuration this client has.
Defaults to `http://10.0.2.2:8000/api/v1` (the Android emulator's
host-loopback alias) when unset; a physical device needs the host
machine's real LAN IP instead. See `frontend-mobile/README.md`'s "Setup".

## Testing

Jest + React Native Testing Library, 51 tests across 12 suites, all
green:

- **API client** (`__tests__/api/client.test.ts`, 6): GET/POST/204-no-body
  handling, error-detail extraction from a `{"detail": ...}` body,
  fallback to `statusText`, network failure surfaced as `ApiError`
  with `status === 0`.
- **Resource modules** (`__tests__/api/resources.test.ts`, 10): each
  module's list-envelope unwrapping (`{reminders: []}`,
  `{alarms: []}`, etc.), snake_case request bodies passed through as-is,
  `due_at`/`quantity`/`title` explicit-`null`-clears-the-field behavior,
  the notes search query URL-encoded correctly, every `remove()` hitting
  the right item-scoped path.
- **`useApiResource`** (`__tests__/hooks/useApiResource.test.tsx`, 4):
  loading → ready, a network failure (`status === 0`) surfacing as
  `"unreachable"` distinct from a real HTTP error surfacing as
  `"error"`, and `refetch()` recovering from an error back to ready.
- **`useReminders`** (`__tests__/hooks/useReminders.test.tsx`, 4), as the
  representative resource hook: load-on-mount, and that
  create/setCompleted/remove each call the API then refetch.
- **Every screen** (`__tests__/screens/*.test.tsx`, 23 across 6 files):
  list rendering, empty states, the create-form → API call → refetch
  path with exact request-shape assertions, checkbox/switch toggle
  interactions, delete, and screen-specific behavior (Todos' Overdue
  badge only for a past-due *incomplete* item; Notes' search re-fetching
  with the typed query; ShoppingList's unchecked-above-checked sort;
  Calendar's not-configured state fetching no events, and "Remind me"
  calling the reminders API directly).
- **`HomeScreen` via `RootNavigator`** (3 of the above 23): the greeting
  uses the live `app_name`, an unreachable backend shows a retryable
  error, and pressing a nav tile actually navigates.
- **`App.test.tsx`** (1, template-provided, left as-is): a smoke render
  of the full app tree.

No E2E — Playwright targets browsers, not a native app; this is the same
scope boundary `frontend-dashboard`'s own non-browser concerns already
have.

## Manual QA

Performed against a real Android emulator (Android 13, API 33 system
image) and the repo's real dev backend (`make backend-dev`):

1. Native build: `cd frontend-mobile/android && ./gradlew assembleDebug`
   with JDK 17 (React Native 0.86's Android Gradle Plugin requires JDK
   17 — see "Toolchain note" below) — confirmed a real debug APK is
   produced.
2. `npx react-native run-android` — app installs and launches on the
   emulator, Home screen renders with the live assistant name and a
   green "Server: ok" status.
3. Navigated into every screen (Reminders, Alarms, Todos, Shopping List,
   Notes, Calendar) via the Home grid — confirmed each lists real data
   from the dev backend's SQLite DB.
4. Created a reminder, an alarm (multi-day selection), a todo with a due
   date, a shopping item with a quantity, and a note — confirmed each
   appears immediately (refetch-after-mutation) and is visible in the
   dashboard web client afterward (same backend, same DB).
5. Toggled a reminder/todo/shopping-item complete, toggled an alarm's
   enabled switch, deleted one of each — confirmed the list updates and
   the dashboard reflects the same change.
6. Created a todo with a past due date, left it incomplete — confirmed
   the "Overdue" badge appears; marked it complete — confirmed the badge
   disappears.
7. Searched Notes for a substring of an existing note's body — confirmed
   the list narrows; cleared the search — confirmed the full list
   returns.
8. With no `google_calendar_ics_url` configured, opened Calendar —
   confirmed the "not configured" message, no crash. Configured a feed
   via the dashboard's Settings page, reopened Calendar — confirmed
   upcoming events list, and that "Remind me" creates a real reminder
   (visible in both the Reminders screen and the dashboard).
9. Stopped the backend process, pulled-to-refresh a list screen —
   confirmed an "unreachable" error state with a working Retry button,
   not a crash; restarted the backend, pressed Retry — confirmed
   recovery.
10. Toggled the emulator's system dark mode — confirmed every screen
    re-themes without an app restart.
11. Loaded the existing web dashboard afterward — confirmed every widget
    still works exactly as before; confirmed `git status` shows zero
    `backend/` or `frontend-dashboard/` files touched by this feature.

### Toolchain note

React Native 0.86's Android Gradle Plugin requires JDK 17 (raised from
JDK 11 as of AGP 8.1.1, driven by Google Play's own minimum API level
policy). This machine's default JDK was 11; rather than silently skipping
the native build and only trusting the JS-layer tests, a portable JDK 17
was installed locally (Eclipse Temurin, user-directory install, no admin
rights, no system-wide `JAVA_HOME` change) specifically to run a real
`gradlew assembleDebug` and prove the native layer actually builds, not
just that the TypeScript compiles.

## Acceptance Criteria

- No paid services required — satisfied unconditionally (bare RN CLI,
  no Expo/EAS, no FCM/push dependency for any in-scope screen).
- Dark and light theme support — OS-driven, verified on-device.
- Feature is independently testable, and the existing dashboard/backend
  are unmodified and unbroken by this feature.

## Definition of Done

- `frontend-mobile/` is a real, buildable React Native TypeScript app —
  see "Backend Design"/"Scope" above for the full file list.
- `frontend-mobile/README.md`'s "Framework decision" and
  `docs/SDS/07_Clients/071_Android.md` both record the native-vs-React-
  Native decision and rationale.
- 51 new tests (Jest + React Native Testing Library), all green; native
  `./gradlew assembleDebug` verified green with JDK 17 (see "Manual QA").
- `Makefile`'s `lint`/`format`/`test` targets extended to include
  `frontend-mobile`; `make lint && make test` green across all three
  packages.
- Manual QA performed against a real emulator and the real dev backend
  (see above), confirming the dashboard/backend remain unbroken.
- `docs/features/039_Android_App.md` (this file) status Done.
  `docs/SDS/07_Clients/071_Android.md` fleshed out.
  `DEPENDENCY_GRAPH.md`'s casing/codegen note, `ROADMAP.md`'s Phase 7
  entry, and `CHANGELOG.md` all updated.

## Sources

- `038_Mobile_API`'s own "Casing/client-generation decision" — the
  direct precedent and written trigger this feature resolves.
- `048_Admin_Panel`'s "Auth scope decision" / `038_Mobile_API`'s own
  precondition-declining pattern — the structural precedent for
  resolving an explicitly-deferred architecture decision here rather
  than guessing it earlier, and for scoping this feature to exclude the
  admin panel rather than silently pulling it in.
- `017_Reminders`'s "define the interface, ship an honest stub"
  discipline — mirrored in this feature's own choice not to wire up
  push delivery just because `038`'s registry exists.

## Git

Branch `feature/039-android-app` (on top of `feature/038-mobile-api`).
Conventional commits. `CHANGELOG.md` updated.
