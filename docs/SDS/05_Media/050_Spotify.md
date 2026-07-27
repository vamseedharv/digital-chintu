# 050 Spotify

Status: **implemented** — see
[docs/features/025_Spotify.md](../../features/025_Spotify.md) for the
full design rationale (the secrets-reuse precondition check, the OAuth
handshake design, and the verified Spotify Premium/Development Mode
platform constraints). This document is the domain-area reference; the
feature doc is the authoritative "why."

## Purpose

Give the assistant playback control and status via a user's own Spotify
account (OAuth Authorization Code flow), visible and controllable on the
Dashboard. Third Phase 5 (Media & Info) feature, after `054_News`.

## Context

The brief's precondition asked whether this feature needs to reuse
`053_Weather`'s secrets storage (`SecretsService`) — it does, more so
than any prior Phase 5 feature: this is the app's first real OAuth
integration, and all three credentials involved (client ID, client
secret, refresh token) are Secrets, never Settings (see the feature
doc's "Precondition check" for the full reasoning). No new Setting was
introduced — everything here is either a Secret or an env-only
deployment constant (the OAuth redirect URIs).

This is an *optional* integration against the user's *own* Spotify
account — Digital Chintu itself charges nothing and works fully with
this feature unconfigured. Spotify's own platform separately requires
Premium (both for the connected account's playback control, and — as of
a verified February 2026 policy change — for the Developer Dashboard
app's owner) — a real, verified external constraint, not a Digital
Chintu charge; see the feature doc's "Provider decision" for the full,
sourced writeup.

## User Stories

- As a user, I register my own free Spotify Developer Dashboard app,
  paste its client ID/secret into Settings, and click "Connect Spotify."
- As a user, I see what's currently playing on the Dashboard and can
  play/pause/skip without leaving it.
- As a user who hasn't configured Spotify, the Dashboard tile shows a
  friendly hint, and every other feature works exactly as before.
- As a developer, every test runs against a fake `SpotifyProvider` —
  never a live Spotify API call or a real OAuth redirect.

## Functional Requirements

1. `app/domain/spotify.py` — `PlaybackState`, `SpotifyTokens`,
   `SpotifyProviderError`/`SpotifyNoActiveDeviceError`/
   `SpotifyPremiumRequiredError`/`SpotifyAuthError`, `SpotifyProvider`
   (Protocol).
2. `app/core/spotify/spotify_provider.py` — `SpotifyApiProvider`: OAuth
   code exchange/refresh against Spotify's Accounts service, playback
   status/control against Spotify's Web API (`httpx`, injectable
   `transport` for tests).
3. `app/services/spotify_service.py` — `SpotifyService`: the OAuth
   state-nonce handshake, playback status/control, all fail-soft via
   `SpotifyUnavailable`. The one stateful singleton among this phase's
   services (holds the in-flight OAuth nonce).
4. `spotify_client_id`/`spotify_client_secret`/`spotify_refresh_token` —
   Secrets, never Settings — see "Context" above.
5. `GET /api/v1/spotify/status`, `PUT`/`DELETE /api/v1/spotify/credentials`,
   `GET /api/v1/spotify/authorize`, `GET /api/v1/spotify/callback`
   (redirect), `DELETE /api/v1/spotify/disconnect`,
   `GET /api/v1/spotify/playback`,
   `POST /api/v1/spotify/playback/{play,pause,next,previous}`.
6. `frontend-dashboard/src/components/dashboard/SpotifyWidget.tsx` — a
   real Dashboard widget: current track/artist/album art, play/pause/
   skip controls. Distinct from the pre-existing `NowPlayingTile`
   placeholder (reserved for a different future feature,
   `028_Media_Controller`).

## Non-functional Requirements

- Cross platform — `httpx` already proven cross-platform via
  `044_Calendar`/`053_Weather`/`054_News`. No native dependency. Works
  on Raspberry Pi, Linux, Windows, and Docker unmodified.
- No paid subscriptions *from Digital Chintu* — satisfied
  unconditionally; see "Context" above for the honest accounting of
  Spotify's own (unrelated) Premium requirement.
- Offline-first where practical: not applicable to the live OAuth/
  playback calls themselves, but their absence degrades gracefully.
- Fails soft: unconfigured, unauthorized, no active device, non-Premium
  account, and generic network/API failures each resolve to a friendly
  outcome, never an unhandled exception.

## UI

- Dark mode / light mode: yes, same Tailwind `dark:` conventions as
  every other widget.
- Glassmorphism: yes, via the shared `WidgetCard`/`Card` shell.
- Responsive: yes, same dashboard grid as every other widget.
- Accessibility: play/pause/skip are real `<button>` elements with
  explicit `aria-label`s.

## Backend

- FastAPI: `app/api/v1/endpoints/spotify.py`.
- Clean Architecture: `app/domain/spotify.py` -> `app/services/
  spotify_service.py` (-> `app/core/spotify/spotify_provider.py`, the
  concrete adapter) -> consumed by `app/api/v1/endpoints/spotify.py`.
- Service Layer: `SpotifyService`.
- Repository Layer: none — every credential goes through the existing
  `SecretsRepository`/`SecretsService`; there's no Spotify-specific
  repository.

## Database

None. Every credential is a Secret in the existing `secrets` table —
see the feature doc's own Database section.

## APIs

| Method | Path | Body | Response |
|---|---|---|---|
| `GET` | `/api/v1/spotify/status` | — | `{"configured": bool, "connected": bool}` |
| `PUT` | `/api/v1/spotify/credentials` | `{"client_id", "client_secret"}` | `{"configured": true}` |
| `DELETE` | `/api/v1/spotify/credentials` | — | `204` |
| `GET` | `/api/v1/spotify/authorize` | — | `{"authorize_url": str}` (`503` if unconfigured) |
| `GET` | `/api/v1/spotify/callback` | `?code&state` or `?error` | `302`/`307` redirect back to Settings |
| `DELETE` | `/api/v1/spotify/disconnect` | — | `204` |
| `GET` | `/api/v1/spotify/playback` | — | `PlaybackState` or `null` (`503` if unavailable) |
| `POST` | `/api/v1/spotify/playback/{play,pause,next,previous}` | — | `204` (`503` on failure) |

## WebSocket Events

None — request/response only.

## Configuration

`SPOTIFY_REDIRECT_URI` (env-only, unset by default),
`SPOTIFY_FRONTEND_REDIRECT_URL` (env-only, default
`http://localhost:5173/settings`), `SPOTIFY_TIMEOUT_SECONDS` (default
10.0) — all env-only, not DB-overridable. See the feature doc's
Configuration section.

## Testing

- **Unit**: `tests/unit/test_spotify_provider.py`,
  `test_spotify_service.py`. Frontend: `SpotifyWidget.test.tsx`.
- **Integration**: `tests/integration/test_spotify_api.py`. Frontend:
  `DashboardPage.test.tsx`/`App.test.tsx`/`SettingsPage.test.tsx`
  (extended).
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/025_Spotify.md`'s own Manual QA checklist — the same
steps, not duplicated here, including the honest note that a full live
OAuth handshake against the real Spotify API wasn't exercised in this
session (no Spotify Developer Dashboard app with Premium was available)
and was instead verified via the integration test suite's fake-provider-
backed handshake.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/025_Spotify.md`, Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new backend
module), documented, and verified against a running dev backend — see
`docs/features/025_Spotify.md`'s own Definition of Done for the complete
file list and verification results, including the honest accounting of
what could and couldn't be exercised against the live Spotify API in this
environment.
