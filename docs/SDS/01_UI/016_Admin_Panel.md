# 016 Admin Panel

Status: **implemented** — see
[docs/features/048_Admin_Panel.md](../../features/048_Admin_Panel.md)
for the full design rationale, including the "Auth scope decision"
section explaining why this ships a minimal, admin-surface-only
credential gate rather than repo-wide authentication (that remains
explicitly deferred to `037_User_Profiles`), and the "Security design"
section also mirrored in
[docs/architecture/06_SECURITY.md](../../architecture/06_SECURITY.md)'s
own "Admin panel authentication" section. This document is the
domain-area reference; the feature doc is the authoritative "why."

## Purpose

An operator-only view of system health/configured-feature status and
plugin listing, with clearly-marked extension points for user/profile
management and logs once those features exist — the first surface in
this app that requires any authentication at all.

## Context

Every other `/api/v1` endpoint remains unauthenticated, unchanged by
this feature — see `docs/architecture/06_SECURITY.md`'s "Not
implemented yet" section for the still-open repo-wide item. `/admin`
has no Dashboard tile; its only entry point is
`components/voice/FallbackNav.tsx`'s already-collapsed-by-default
manual navigation menu, the least prominent place in the app for an
operator-only surface.

## User Stories

- As an operator, I can sign in with a single shared admin password to
  see which optional features are configured and which plugins were
  discovered.
- As an operator, I can be confident that no unauthenticated request
  can reach anything under `/api/v1/admin/*`.
- As a developer, I see exactly what's built and what's coming
  (Users/Logs) rather than a missing tile or a broken link.

## Functional Requirements

1. `app/domain/admin_auth.py` — `AdminSession`,
   `AdminAuthUnavailable`, `InvalidAdminCredentials`.
2. `app/services/admin_auth_service.py`'s `AdminAuthService` — login/
   logout/validate, in-memory sliding-expiry sessions.
3. `GET /api/v1/admin/auth/status`, `POST /api/v1/admin/auth/login`,
   `POST /api/v1/admin/auth/logout`, `GET /api/v1/admin/overview`
   (protected via `require_admin_session`, `app/api/v1/deps.py`).
4. `frontend-dashboard/src/api/admin.ts`/`api/plugins.ts`,
   `admin/AdminAuthContext.ts`/`AdminAuthProvider.tsx`/
   `useAdminAuthContext.ts` (scoped to the `/admin` route only).
5. `routes/AdminPage.tsx` — login form, System overview, Plugins, and
   two extension-point placeholder sections (Users, Logs).

## Non-functional Requirements

- Cross platform — no new native dependency (`secrets`/`hmac` are
  stdlib).
- No paid subscriptions — a local credential/session mechanism only.
- Fails soft — unconfigured/wrong-password/invalid-session all resolve
  to a distinct, friendly state.
- **Auth-bypass-resistant by construction** — see the architecture
  doc's "Admin panel authentication" section: constant-time password
  comparison, unguessable session ids, and identical failure responses
  regardless of *why* access was denied.

## UX Flow

`FallbackNav` → `/admin` → login form (if no valid session) → shell
(System overview + Plugins + Users/Logs placeholders) → "Log out"
returns to the login form. No Dashboard tile, no other entry point.

## UI Components

`AdminPage` (extends `VoiceSurface`, reuses `Card`/`Heading`/`Text`/
`Button`/`EmptyState`/`Skeleton`) — no new shared primitive introduced.

## Backend Design

See [docs/features/048_Admin_Panel.md](../../features/048_Admin_Panel.md)'s
own "Backend Design" section.

## Database

None — sessions are in-memory only.

## APIs

See [docs/features/048_Admin_Panel.md](../../features/048_Admin_Panel.md)'s
own "APIs" table.

## WebSocket Events

None.

## Configuration

`ADMIN_PASSWORD`, `ADMIN_SESSION_TTL_SECONDS` — both env-only.

## Test Plan

See the feature doc's own "Testing" section — unit (`AdminAuthService`,
including a full sliding-expiry matrix), integration (the auth API,
including the required auth-bypass-attempt suite: no cookie, a forged
cookie, a session from a different service instance, and an
unconfigured panel), and frontend unit tests for both the auth
provider and the page shell. No E2E — an opt-in, env-only-configured
feature, same convention as `027_Photo_Frame`/`034_Search`/
`035_File_Manager`.

## Manual QA

See the feature doc's own "Manual QA" section — includes two live
auth-bypass attempts against the real running backend.

## Claude Code Prompt

See [docs/features/048_Admin_Panel.md](../../features/048_Admin_Panel.md)
for the original brief.

## Definition of Done

See the feature doc's own "Definition of Done" section.
