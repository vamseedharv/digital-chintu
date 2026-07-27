# 014 Notification Center

Status: **implemented** — see
[docs/features/029_Notifications.md](../../features/029_Notifications.md)
for the full design rationale (the precondition check confirming
`017_Reminders`/`018_Alarms`'s `NotificationSink` interface was
implemented for real rather than replaced, and the "Architecture" section
explaining the `NotificationService`/`NotificationCenterSink`/
`NotificationBroadcaster` split). This document is the domain-area
reference; the feature doc is the authoritative "why."

## Purpose

A single in-app place — a bell icon with an unread badge, a history
panel, and ephemeral toasts — that any backend feature can push a
notification to via one defined interface, replacing `017_Reminders`'
original `LoggingNotificationSink` server-log stand-in with something a
user actually sees.

## Context

Composes over `017_Reminders`'/`018_Alarms`' own already-existing
`NotificationSink` Protocol (`app/domain/notifications.py`) — this
feature provides the real implementation the Protocol was always meant to
get, not a new interface. `014_Conversation_UI`'s `/ws/conversation` is
the direct structural precedent for this feature's own
`/ws/notifications` (same connection-fan-out shape, same "register
alongside REST routes" API-guidelines convention).

## User Stories

- As a user, when a reminder or alarm fires, I see a toast appear
  immediately, without reloading the page.
- As a user, I can open a bell icon at any time to see everything that's
  notified me recently, mark items read, and clear old ones.
- As a developer building a future feature, I can notify a user of
  anything by constructing a `Notification` and calling the injected
  `NotificationSink.notify()` — no UI code of my own to write.

## Functional Requirements

1. `app/domain/notifications.py` — `Notification` (gains `source`),
   `NotificationRecord`, `NotificationSink` (Protocol, unchanged shape).
2. `app/services/notification_service.py` — `NotificationService`:
   persist-and-prune history, plus the read/unread/delete operations.
3. `app/core/notifications/notification_center_sink.py`'s
   `NotificationCenterSink` (the real `NotificationSink`) +
   `broadcaster.py`'s `NotificationBroadcaster` (WebSocket fan-out).
4. `GET`/`PATCH`/`POST`/`DELETE /api/v1/notifications[/{id}]`,
   `GET /api/v1/ws/notifications`.
5. `frontend-dashboard/src/notifications/` — `NotificationCenterContext`/
   `NotificationCenterProvider`, holding the one shared WebSocket
   connection, fetched history, derived unread count, and toast queue.
6. `components/notifications/{NotificationBell,NotificationPanel,Toast,ToastStack}.tsx`
   — real UI, no placeholder ever existed for this surface.

## Non-functional Requirements

- Cross platform — no new native dependency of any kind.
- No paid subscriptions — an in-app-only surface, no push service.
- Offline-first where practical: the WebSocket reconnects automatically
  (same backoff pattern `useConversation.ts` already established); the
  REST history remains readable even while disconnected.
- Fails soft: a history-fetch failure shows an inline error in the panel
  without breaking the rest of the app; a dropped WebSocket connection
  reconnects rather than silently going stale.

## UI

- Dark mode / light mode: yes, via the existing Tailwind `dark:`
  conventions and the newly-extracted `floating-surface` utility (see
  `docs/architecture/09_UI_DESIGN_SYSTEM.md`'s "Floating surfaces"
  section).
- Glassmorphism: `floating-surface` (`glass` + a real elevation shadow),
  used by both the toast stack and the dropdown panel.
- Responsive: the bell/panel sit in the same per-page top-right slot
  `FallbackNav` already uses on every AppShell-child page; the toast
  stack is a fixed bottom-right overlay independent of page layout.
- Accessibility: the panel is a `role="dialog"`, closes on outside-click
  or Escape; the toast region is `role="status"` (an implicit
  `aria-live="polite"`) so a screen reader announces new toasts without
  needing focus to move; every action button carries a real
  `aria-label`.

## Backend

- FastAPI: `app/api/v1/endpoints/notifications.py` (REST + the
  `/ws/notifications` route).
- Clean Architecture: `app/domain/notifications.py` -> `app/services/
  notification_service.py` -> `app/repositories/
  notification_repository.py`, consumed by both the API layer and (via
  the core-layer `NotificationCenterSink`) `017`/`018`'s scheduler
  runtimes.
- Service Layer: `NotificationService`.
- Repository Layer: `NotificationRepository`.

## Database

`notifications` — the ninth table. See
[docs/architecture/03_DATABASE_DESIGN.md](../../architecture/03_DATABASE_DESIGN.md)'s
own `notifications` section for the full schema.

## APIs

| Method | Path | Response |
|---|---|---|
| `GET` | `/api/v1/notifications` | `{"notifications": [...], "unread_count": N}` |
| `PATCH` | `/api/v1/notifications/{id}` | Updated `Notification` (`404` if missing) |
| `POST` | `/api/v1/notifications/read-all` | `204` |
| `DELETE` | `/api/v1/notifications/{id}` | `204` (`404` if missing) |
| `DELETE` | `/api/v1/notifications` | `204` |

## WebSocket Events

`GET /api/v1/ws/notifications` — pushes `{"type": "notification", ...}`
for every newly recorded notification; push-only, same shape as
`/ws/conversation`.

## Configuration

`NOTIFICATION_HISTORY_LIMIT` (env-only, default 200) — bounds history via
pruning on write. No Setting, no Secret.

## Testing

- **Unit**: `tests/unit/test_notification_{repository,service,broadcaster,center_sink}.py`,
  updated `test_alarm_sink.py`. Frontend:
  `NotificationCenterProvider.test.tsx` (via `renderHook`),
  `NotificationBell.test.tsx`, `Toast.test.tsx`, `ToastStack.test.tsx`.
- **Integration**: `tests/integration/test_notifications_api.py`
  (including a real WebSocket push). Frontend: extended
  `DashboardPage.test.tsx`/`ConversationPage.test.tsx`/
  `SettingsPage.test.tsx`/`App.test.tsx`.
- **E2E**: `tests/e2e/notifications.spec.ts` — a fired reminder pushed
  live to the bell/toast/history through the real backend.

## Manual QA

See `docs/features/029_Notifications.md`'s own Manual QA checklist — the
same steps, not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/029_Notifications.md`, Status:
Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new/
modified backend module), documented, and verified against a running dev
backend, a real browser session, and an automated E2E run — see
`docs/features/029_Notifications.md`'s own Definition of Done for the
complete file list and verification results.
