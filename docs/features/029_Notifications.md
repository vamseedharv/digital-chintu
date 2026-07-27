# 029 Notifications

## Status: Done

An in-app notification center — toast + history — that any backend
feature pushes to via a defined interface. Implements the real delivery
mechanism `017_Reminders`/`018_Alarms` stubbed and rewires both onto it.
First Phase 6 (UI Depth) feature.

## Precondition check

`017_Reminders` defined `app/domain/notifications.py`'s `Notification`/
`NotificationSink` Protocol and shipped `LoggingNotificationSink` (logs at
INFO level) as an honest stand-in, explicitly deferring "the real,
user-facing delivery mechanism (dashboard toast, push, etc.)" to this
feature. `018_Alarms` built `AlarmNotificationSink` on top of the same
Protocol — always logged, plus an optional TTS announcement.

This feature keeps the `NotificationSink` Protocol's shape completely
unchanged (still just `async def notify(self, notification: Notification)
-> None`) and provides the real implementation,
`app/core/notifications/notification_center_sink.py`'s
`NotificationCenterSink`. `017`/`018` needed **no business-logic changes**
— only their wiring in `app/main.py` changed, from
`LoggingNotificationSink()`/a hand-rolled `AlarmNotificationSink` to the
real sink. `AlarmNotificationSink` itself was refactored from "always
logs directly" to "always delegates to an injected `NotificationSink`
first" (see "Architecture" below) so an alarm now shows up in the in-app
center too, not just in server logs — the one genuine code change to
`018`'s own module, and a small, mechanical one (its own unit tests were
updated to assert delegation instead of log output; its behavior — always
deliver, then optionally speak — is unchanged).

## Objective

Give every backend feature a single, real way to notify a user of
something that happened, and give the user a single place to see it: an
unread-badged bell that opens a history panel, plus an ephemeral toast for
whatever just arrived — both fed by one live WebSocket connection, not
polling.

## Scope

- The real `NotificationSink` implementation: persists every notification
  to a durable, bounded history and pushes it live to every connected
  client.
- A REST surface for that history (list, mark read/unread, mark all read,
  delete one, clear all).
- A `GET /api/v1/ws/notifications` WebSocket that pushes each newly
  recorded notification the moment it happens.
- `017_Reminders`/`018_Alarms` rewired onto the real sink instead of their
  stub.
- Frontend: a shared `NotificationCenterProvider` (history + live
  connection + unread count), a bell icon + dropdown history panel, and
  an app-wide toast stack.
- The first extracted shared design tokens beyond `glass` itself, since
  this is the first feature needing the same "floats above the page"
  surface in two independent places (toast, dropdown panel).

## Architecture

### Backend: two collaborating pieces, not one

- `app/services/notification_service.py`'s `NotificationService` —
  request-scoped business logic (mirrors every other `get_*_service`
  dependency in this app): `record_notification()` persists + prunes,
  plus `list_notifications()`/`mark_read()`/`mark_all_read()`/
  `delete_notification()`/`clear_all()`/`get_unread_count()` back the REST
  surface. Deliberately does **not** implement `NotificationSink` itself
  — that Protocol's `notify()` returns `None`, but the WebSocket push
  needs the created `NotificationRecord` back, and giving this service a
  same-named-but-different-signature method would be confusing, not
  reused.
- `app/core/notifications/notification_center_sink.py`'s
  `NotificationCenterSink` — the actual `NotificationSink`
  implementation. Resolves a fresh DB session per `notify()` call via an
  injected `get_db_session` (reusing `app/main.py`'s own
  `_make_db_session_factory`, the same "resolve fresh, don't cache"
  precedent `ReminderRuntime`/`AlarmRuntime` already established for
  themselves — this sink is invoked from that same kind of scheduler-
  sweep context, not a request), builds a `NotificationService` around
  that session, persists via `record_notification()`, then hands the
  resulting record to a `NotificationBroadcaster` to push live.
- `app/core/notifications/broadcaster.py`'s `NotificationBroadcaster` —
  a plain WebSocket connection-fan-out, structurally identical to
  `app/core/voice/conversation.py`'s `ConversationRuntime` (a
  `ConnectionLike` Protocol, a `set` of connections, a failing
  `send_json` silently drops just that connection) but with **no**
  `start()`/`stop()` lifecycle and no event-bus subscription: there's no
  upstream bus here — `NotificationCenterSink` calls `broadcast()`
  directly, right after persisting. Constructed once in `app/main.py`
  and stored on `app.state.notification_broadcaster` so both the sink
  (wired into `ReminderRuntime`/`AlarmRuntime`) and the WebSocket route
  (`app/api/v1/endpoints/notifications.py`) share the same connection
  set.

This split exists because the two things a notification needs — "durable
history, queryable by REST" and "an already-open set of live client
connections" — have different lifetimes: `NotificationService` is cheap
and request-scoped (one per HTTP request, via `Depends`), while the
broadcaster must be a genuine singleton (the same set of sockets across
every request). Combining them into one class would force the
request-scoped side to somehow reach a singleton, backwards from every
other `get_*_service` dependency in this app.

### `AlarmNotificationSink` as a decorator, not a duplicate baseline

Before this feature, `AlarmNotificationSink.notify()` always called
`logger.info(...)` directly as its "baseline" delivery, then optionally
added TTS on top. That baseline is now "delegate to whatever real
`NotificationSink` is injected" instead of a hardcoded log call:

```python
async def notify(self, notification: Notification) -> None:
    await self._sink.notify(notification)
    # ...then the TTS announcement, unchanged...
```

`app/main.py` wires `AlarmNotificationSink(sink=notification_center_sink,
tts_runtime=..., audio_device=...)` — the same `NotificationCenterSink`
instance `ReminderRuntime` uses. An alarm now shows up in the in-app
notification center exactly like a reminder does, with the TTS
announcement layered on top as its own, additional, "louder" delivery —
not a replacement for it. If the wrapped sink itself raises, that
exception propagates (not swallowed) — the scheduler runtime calling this
sink is already responsible for catching per-notification failures (see
`app/core/alarms/runtime.py`'s own `except Exception: logger.exception`
around every `notify()` call), the same posture `017`/`018` already held
themselves to; only the TTS/playback half of this sink is deliberately
fail-soft (a missing voice model or output device shouldn't also lose the
in-app record).

### `source`, not a new field-per-feature

`Notification` (the input side) gained one new field, `source: str =
"system"` — a free-text provenance tag, the same "arbitrary string, never
interpreted by the app itself" shape `ContextFactModel.source`
(`033_Context_Memory`) already established. Defaulted so no existing
caller of `Notification(...)` needed to change; `ReminderRuntime`/
`AlarmRuntime` are the first two to set it explicitly (`"reminder"`/
`"alarm"`), purely so the notification center can show a category, never
for a routing decision.

### Frontend: one shared connection, two independent surfaces

`frontend-dashboard/src/notifications/NotificationCenterProvider.tsx` is
mounted once at the app root (`main.tsx`, alongside
`MediaControllerProvider`) — it owns the one WebSocket connection, the
fetched history, the derived unread count, and the ephemeral toast queue,
exposed via `NotificationCenterContext`. Two presentation surfaces read
from it independently:

- `NotificationBell`/`NotificationPanel` — placed on every AppShell-child
  page (Dashboard, Conversation, Settings) next to the existing
  `FallbackNav` manual-navigation toggle, the same per-page placement
  `FallbackNav` itself already uses (this app has no shared header/
  sidebar — see `AppShell.tsx`'s own docstring — so there's no single
  place to mount it once). Not shown on `/onboarding`, `/media`,
  `/photo-frame`, which are siblings of `AppShell`, not children (see
  `router.tsx`), and are deliberately chrome-free immersive views.
- `ToastStack` — mounted once in `AppShell.tsx` itself (a fixed-position
  overlay above the `<Outlet>`), since a toast is app-wide ephemeral
  feedback that can arrive regardless of which AppShell-child page is
  active, unlike the bell's own deliberately-per-page placement.

`unreadCount` is derived (`useMemo`) from the history array itself
(`notifications.filter(n => !n.read).length`) rather than tracked as
independent state — the initial REST fetch's own `unread_count` and the
history list it returns already agree by construction, and every local
mutation (mark read, delete, a live push) updates the same history array,
so a separately-tracked counter would just be a second source of truth to
keep in sync for no benefit.

## Non-goals

- No push notifications to a phone/device outside the browser tab — "in-
  app" means exactly that; a native/OS-level push channel is a distinct,
  much larger feature (would need a service worker, VAPID keys, and a
  subscription-management story) not asked for here.
- No per-notification severity/priority (info/warning/error) — every
  notification renders identically today; `source` is a category tag,
  not a severity axis. Add one only once a real feature needs to visually
  distinguish "FYI" from "urgent".
- No notification preferences/settings (e.g. "mute alarms in the
  center") — every notification a backend feature sends is always
  recorded and pushed; muting by source is a plausible future Settings
  addition, not built here.
- No foreign key from `notifications` back to whatever reminder/alarm/
  etc. produced it — `source` is a free-text tag for display only, the
  same "no relational link" posture `019_Todo`/`020_Shopping_List`/
  `021_Notes` already hold for themselves (see
  `docs/architecture/03_DATABASE_DESIGN.md`'s "Not implemented yet").
- No native OS notification API (e.g. the browser's `Notification`
  constructor) — the in-app toast/bell is the entire surface; a
  permission-gated OS-level notification is a separate, opt-in feature.

## Functional Requirements

1. `app/domain/notifications.py` — `Notification` gains `source: str =
   "system"`; new `NotificationRecord` (id, title, body, source,
   created_at, read_at, with a `read` property). `NotificationSink`
   Protocol unchanged.
2. `app/db/models.py`'s `NotificationModel` /
   `alembic/versions/0009_create_notifications_table.py` — the ninth
   table (see Database).
3. `app/repositories/notification_repository.py` — plain CRUD plus
   `count_unread()`, `mark_all_read()`, `delete_all()`, and `prune(keep)`
   (deletes the oldest rows beyond a count).
4. `app/services/notification_service.py`'s `NotificationService` —
   `record_notification()` persists then prunes to
   `NOTIFICATION_HISTORY_LIMIT`; the rest of its methods back the REST
   surface directly, no extra validation (a notification's title/body
   were already validated by whatever feature produced them).
5. `app/core/notifications/broadcaster.py`'s `NotificationBroadcaster` +
   `app/core/notifications/notification_center_sink.py`'s
   `NotificationCenterSink` — see "Architecture" above.
6. `app/core/notifications/alarm_sink.py`'s `AlarmNotificationSink` —
   refactored to delegate to an injected `NotificationSink` (see
   "Architecture" above).
7. `GET`/`PATCH`/`POST`/`DELETE /api/v1/notifications[/{id}]` +
   `GET /api/v1/ws/notifications` — see APIs.
8. `app/main.py` — constructs one `NotificationBroadcaster` (stored on
   `app.state.notification_broadcaster`) and one `NotificationCenterSink`
   wrapping it; wires the sink into both `ReminderRuntime` and (via
   `AlarmNotificationSink`) `AlarmRuntime`, replacing
   `LoggingNotificationSink`.
9. `frontend-dashboard/src/notifications/` (context/provider/hook),
   `src/api/notifications.ts`,
   `components/notifications/{Toast,ToastStack,NotificationBell,NotificationPanel}.tsx`
   — see Frontend below.

## Delivery semantics

A notification is recorded and broadcast **after** the backend feature
that produced it already committed its own state change (e.g.
`ReminderRuntime.check_due_reminders_now()` marks a reminder fired
*before* calling `notify()` — a pre-existing `017` decision, unchanged
here). If `NotificationCenterSink.notify()` itself fails (a DB error, a
broadcast exception), the calling runtime's own `except Exception:
logger.exception(...)` around each `notify()` call (already present in
`ReminderRuntime`/`AlarmRuntime` since `017`/`018`) absorbs it — a failed
notification delivery never re-fires the underlying reminder/alarm, the
same "missed, never duplicated" safety property `017`'s own "Delivery
semantics" section established for its `LoggingNotificationSink` stand-in
and which now holds for the real sink too.

Within `NotificationCenterSink.notify()` itself, persistence happens
before broadcast — a client that's connected sees a record that already
exists in history (so a page reload immediately after a toast never shows
"missing" history), never one that was broadcast but failed to persist.

## Database

The ninth table, `notifications` — see Functional Requirement #2 and
[03_DATABASE_DESIGN.md](../architecture/03_DATABASE_DESIGN.md) (updated
alongside this feature).

| Column | Type | Notes |
|---|---|---|
| `id` | `INTEGER`, primary key, autoincrement | Surrogate key, same convention as every table since `reminders`. |
| `title` | `VARCHAR(200)`, not null | Carried over as-is from whatever `Notification` a feature delivered. |
| `body` | `TEXT`, not null | May be an empty string — a real value, not `NULL`. |
| `source` | `VARCHAR(64)`, not null, default `"system"` | Free-text provenance tag, never interpreted by the app. |
| `created_at` | `DATETIME`, not null | UTC, set on insert. |
| `read_at` | `DATETIME`, nullable | `NULL` means unread. |

No `updated_at` (a notification is never edited, only marked read/
deleted) and no indexes beyond the primary key — bounded by
`NOTIFICATION_HISTORY_LIMIT` pruning on write instead, since (unlike
every other table in this app) notification history has no natural
"small by household scale" cap of its own.

## APIs

| Method | Path | Body | Response | Notes |
|---|---|---|---|---|
| `GET` | `/api/v1/notifications` | — | `{"notifications": [...], "unread_count": N}` | Newest first. |
| `PATCH` | `/api/v1/notifications/{id}` | `{"read": bool}` (default `true`) | `Notification` | `404` if missing. `{"read": false}` marks it unread again. |
| `POST` | `/api/v1/notifications/read-all` | — | `204` | Marks every unread notification read. |
| `DELETE` | `/api/v1/notifications/{id}` | — | `204` | `404` if missing. |
| `DELETE` | `/api/v1/notifications` | — | `204` | Clears all history — always succeeds. |
| `GET` (WS) | `/api/v1/ws/notifications` | — | `{"type": "notification", "id", "title", "body", "source", "created_at", "read_at"}` per push | Push-only, no inbound messages, same shape as `/ws/conversation`. |

`Notification` response shape: `{"id", "title", "body", "source",
"created_at", "read_at", "read"}`.

## WebSocket Events

`GET /api/v1/ws/notifications` — the app's second real WebSocket (after
`014_Conversation_UI`'s `/ws/conversation`), registered the same way per
`docs/architecture/04_API_GUIDELINES.md`'s "alongside REST routes"
convention. Pushes `{"type": "notification", ...}` for every newly
recorded notification; never expects a client message.

## Configuration

One new env-only setting, the same deployment-knob tier as
`youtube_max_results`/`news_max_headlines`:

| Setting | Env var | Type | Default |
|---|---|---|---|
| Notification history cap | `NOTIFICATION_HISTORY_LIMIT` | `int` (10-2000) | `200` |

## Testing

- **Unit**: `test_notification_repository.py` (CRUD, `count_unread`,
  `mark_all_read`, `delete_all`, `prune` — keeps only the most recent N),
  `test_notification_service.py` (`record_notification` persists +
  prunes, every read/mutate method), `test_notification_broadcaster.py`
  (fan-out to every connection, a failing connection dropped without
  affecting others, disconnect), `test_notification_center_sink.py`
  (persists + broadcasts the real record, prunes via the injected
  limit), `test_alarm_sink.py` (rewritten — delegation to a fake wrapped
  sink instead of asserting log output, a raising wrapped sink's
  exception propagating instead of being swallowed, every existing
  TTS-path case retained), `test_logging_notification_sink.py`
  (unchanged — still a valid, simpler `NotificationSink` double).
  `test_migrations.py` gained two tests for revision `0009`. Frontend:
  `NotificationCenterProvider.test.tsx` (via `renderHook` + a
  `FakeWebSocket`, mirroring `useConversation.test.ts`'s own pattern —
  initial fetch, a live push prepending history + queuing a toast, a
  malformed frame ignored, every mutation action, reconnect-on-close),
  `NotificationBell.test.tsx`, `Toast.test.tsx`, `ToastStack.test.tsx`.
- **Integration** (`test_notifications_api.py`): the full REST surface,
  and — since there's no public "create a notification" endpoint by
  design — every test produces a real notification the same way
  production does, by making a `017`/`018` reminder/alarm actually due
  and running the real scheduler sweep, proving the REST surface *and*
  `017`/`018`'s rewiring onto the real sink in one pass. Includes a real
  WebSocket push test (`client.websocket_connect`, mirroring
  `test_conversation_api.py`'s own approach) and a dropped-connection-
  doesn't-crash-a-later-broadcast test. OpenAPI schema coverage. Full
  suite: 1119 passed (the same 9 pre-existing environment-dependent
  voice-extras failures already documented since `015`/`016`/`031`-`034`
  — unrelated to this feature).
- **E2E** (`tests/e2e/notifications.spec.ts`): a fired reminder pushed
  live to the bell's unread badge, the toast stack, and the history
  panel, through the real dev backend's real scheduler and a real
  browser WebSocket connection — no mocking anywhere in this path,
  proving the full pipeline end to end. `REMINDER_CHECK_INTERVAL_SECONDS=2`
  for this e2e run (see `playwright.config.ts`), same as
  `reminders.spec.ts`'s own equivalent test.

## Manual QA

1. Open the Dashboard — confirm the bell icon appears next to the manual-
   navigation toggle, with no unread badge.
2. Create a reminder due in the next minute; wait for the scheduler's
   sweep — confirm a toast appears with the reminder's title, and the
   bell's badge shows an unread count, with no page reload.
3. Click the bell — confirm the panel shows the reminder as unread, with
   "Mark all read"/"Clear all" actions visible.
4. Click the per-item mark-read control — confirm it visually updates and
   the badge count decreases.
5. Delete a notification, then clear all — confirm the panel shows the
   empty state afterward.
6. Repeat with an alarm (set one due in the next few seconds) — confirm
   it also appears in the center (source "alarm") in addition to its
   existing spoken TTS announcement (if the `voice` extras are
   installed) — both delivery paths fire from the same event, not one in
   place of the other.
7. Open two browser tabs on the Dashboard; fire a reminder — confirm both
   tabs' toast/badge update, proving the broadcast reaches every
   connected client, not just the one that created it.
8. Restart the backend process — confirm previously-recorded
   notifications are still present in the history panel on next load
   (durable, not in-memory).

Verified against a running dev backend + browser session (steps 1-5, 7)
and the automated E2E test (step 2's live-push path, steps 3-4's
mark-read path). Step 6 (alarm TTS) and step 8 (restart) were verified by
code inspection and the corresponding automated tests
(`test_alarm_sink.py`'s delegation tests; `notifications` being a real
SQLite table, same persistence guarantee already proven for `reminders`/
`alarms` in `017`/`018`'s own Manual QA) rather than a live TTS-enabled
session, since the `voice` extras are not installed in this development
environment — the same documented limitation `013`/`018`'s own Manual QA
sections already carry.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker — no new native
  dependency, no new external service.
- Dark and light themes supported (`floating-surface` follows the same
  `dark:` conventions every other surface in this app uses).
- No paid services required.
- Feature is independently testable — every backend test runs against a
  fake `NotificationSink`/broadcaster/session factory; the frontend
  provider is tested against a `FakeWebSocket`, no real network needed.

## Definition of Done

- Backend: `app/domain/notifications.py` (extended), `app/db/models.py`
  (extended), `alembic/versions/0009_create_notifications_table.py`,
  `app/repositories/notification_repository.py`,
  `app/services/notification_service.py`,
  `app/core/notifications/{broadcaster,notification_center_sink}.py`
  (new), `app/core/notifications/alarm_sink.py` (refactored),
  `app/api/v1/endpoints/notifications.py` (registered in `router.py`),
  `app/api/v1/deps.py` (extended), `app/core/config.py` (one new
  setting), `app/main.py` wiring, `.env.example` updated.
- Frontend: `src/notifications/{NotificationCenterContext,
  NotificationCenterProvider,useNotificationCenterContext}.ts(x)`,
  `src/api/notifications.ts`,
  `components/notifications/{Toast,ToastStack,NotificationBell,NotificationPanel}.tsx`,
  wired into `main.tsx`/`AppShell.tsx`/`DashboardPage.tsx`/
  `ConversationPage.tsx`/`SettingsPage.tsx`, i18n keys added (English +
  Spanish), `index.css` gained `--shadow-elevated`/`floating-surface`.
- Backend tests: 100% coverage on every new/modified notification
  module; full suite 1119 passed (9 pre-existing unrelated failures).
  Frontend: full suite 314 passed across 53 files (58 new tests for this
  feature). E2E: `notifications.spec.ts` passing against a real dev
  backend.
- `make lint && make test` green (backend `ruff`/`mypy`/`lint-imports`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend + browser (see Manual
  QA above for exactly which steps were verified live vs. by code
  inspection, and why).
- `docs/architecture/03_DATABASE_DESIGN.md` updated with the
  `notifications` schema. `docs/architecture/09_UI_DESIGN_SYSTEM.md`
  updated with the extracted `floating-surface` tokens.
  `docs/SDS/01_UI/014_Notification_Center.md` fleshed out.
- `ROADMAP.md`'s Phase 6 marked started (`029` done). `CHANGELOG.md`
  updated.

## Sources

- This repo's own `017_Reminders`/`018_Alarms` precedent — the primary
  source: the `NotificationSink` interface this feature implements was
  entirely defined by `017` already; `018`'s own `AlarmNotificationSink`
  decorator shape is what this feature's refactor of it preserves.
  `014_Conversation_UI`'s `ConversationRuntime`/`/ws/conversation` is the
  direct structural precedent for `NotificationBroadcaster`/
  `/ws/notifications` (same connection-fan-out shape, same "register
  alongside REST routes" convention from
  `docs/architecture/04_API_GUIDELINES.md`). `028_Media_Controller`'s own
  Context/Provider/hook three-file split and app-root provider-mounting
  pattern is what `notifications/` mirrors on the frontend.

## Git

Branch `feature/029-notifications` (on top of
`feature/028-media-controller`). Conventional commits. CHANGELOG updated.
