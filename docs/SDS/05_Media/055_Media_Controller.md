# 055 Media Controller

Status: **implemented** — see
[docs/features/028_Media_Controller.md](../../features/028_Media_Controller.md)
for the full design rationale (the precondition check confirming
`025_Spotify`/`026_YouTube` were built first, and the "Architecture"
section explaining why the abstraction genuinely splits across the
backend and frontend rather than being one shared interface). This
document is the domain-area reference; the feature doc is the
authoritative "why."

## Purpose

A single now-playing widget/control surface on the Dashboard (and a
matching fullscreen `/media` view) that adapts to whichever media
source — Spotify or YouTube — is currently active, without hardcoding
an assumption that only one provider will ever exist. Sixth and final
Phase 5 (Media & Info) feature, **closing the phase**.

## Context

Composes over `050_Spotify`'s own already-existing playback
endpoints and `051_YouTube`'s own already-existing embedded-IFrame
selection — it adds no new playback capability of its own. Spotify is
backend-authoritative (the backend can query real playback state at any
time); YouTube has no backend truth at all (playback is entirely
client-side). This asymmetry is why the "media-source abstraction" this
feature provides is genuinely two-layered: a real backend `MediaSource`
Protocol for backend-authoritative sources (today: just Spotify), and a
frontend-only `NowPlayingInfo` shape both Spotify's backend response and
YouTube's client-only state normalize into for the UI layer.

## User Stories

- As a user, I see one "Now Playing" tile on the Dashboard regardless of
  whether I'm playing something on Spotify or watching a YouTube video.
- As a user, I get the transport controls (play/pause/skip, or just
  stop) that actually make sense for whichever source is active — not a
  fixed set that doesn't fit every source.
- As a user, switching from one source to another (e.g. selecting a
  YouTube video while Spotify was already playing) updates the tile
  immediately to reflect what I just started.
- As a developer, every backend test runs against a fake `MediaSource`
  or a fake Spotify provider — never a live external API call.

## Functional Requirements

1. `app/domain/media.py` — `NowPlaying`, `MediaSourceError`,
   `MediaSource` (Protocol).
2. `app/core/media/spotify_media_source.py` — `SpotifyMediaSource`:
   adapts `050_Spotify`'s own `SpotifyService` to the unified interface.
3. `app/services/media_controller_service.py` — `MediaControllerService`:
   aggregates zero or more backend-authoritative sources into one
   now-playing snapshot and one set of delegated transport controls.
4. `GET /api/v1/media/now-playing`,
   `POST /api/v1/media/{play,pause,next,previous}`.
5. `frontend-dashboard/src/media/` — `MediaControllerContext`/
   `MediaControllerProvider`, holding YouTube's client-only "now
   playing" state (the one piece of cross-widget state this feature
   needs, since no backend truth exists for it).
6. `src/api/useNowPlaying.ts` — reconciles Spotify's backend-reported
   state with YouTube's context-based state, picking whichever was most
   recently activated; real `NowPlayingTile`/`MediaPage`.

## Non-functional Requirements

- Cross platform — no new dependency of any kind.
- No paid subscriptions — satisfied unconditionally; adds no new
  external dependency beyond `050`/`051`'s own already-established terms.
- Offline-first where practical: not applicable beyond what `050`/`051`
  already established for themselves.
- Fails soft: no source configured, a failing source, or nothing
  currently playing all resolve to a friendly "Nothing playing yet"
  state, never an unhandled exception.

## UI

- Dark mode / light mode: yes, via the existing `--aria-*` design
  tokens every other Aria-surface widget already uses.
- Glassmorphism: `WidgetCard`'s existing glass shell, unchanged.
- Responsive: yes, same patterns `SpotifyWidget`/`PhotoFrameSlideshow`
  already proved.
- Accessibility: transport controls only render when the active
  source's own capabilities actually support them, each with a real
  `aria-label`.

## Backend

- FastAPI: `app/api/v1/endpoints/media.py`.
- Clean Architecture: `app/domain/media.py` -> `app/services/
  media_controller_service.py` (-> `app/core/media/spotify_media_
  source.py`, the concrete adapter) -> consumed by
  `app/api/v1/endpoints/media.py`.
- Service Layer: `MediaControllerService`.
- Repository Layer: none — a stateless aggregation, no persistence of
  its own.

## Database

None.

## APIs

| Method | Path | Response |
|---|---|---|
| `GET` | `/api/v1/media/now-playing` | Normalized now-playing snapshot, or `null` |
| `POST` | `/api/v1/media/play` | `204` (`503` if nothing is active or the command fails) |
| `POST` | `/api/v1/media/pause` | Same as `play` |
| `POST` | `/api/v1/media/next` | Same as `play` |
| `POST` | `/api/v1/media/previous` | Same as `play` |

## WebSocket Events

None — request/response only; rotation/reconciliation is a client-side
fetch-on-mount plus React context, no server push.

## Configuration

None — no new env var, Setting, or Secret. Reuses `050_Spotify`'s
existing three Secrets.

## Testing

- **Unit**: `tests/unit/test_spotify_media_source.py`,
  `test_media_controller_service.py`. Frontend: `useNowPlaying.test.tsx`
  (via `renderHook`), `NowPlayingTile.test.tsx`, `MediaPage.test.tsx`.
- **Integration**: `tests/integration/test_media_api.py`. Frontend:
  extended `DashboardPage.test.tsx`/`App.test.tsx`/`YouTubeWidget.test.tsx`.
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/028_Media_Controller.md`'s own Manual QA checklist —
the same steps, not duplicated here.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/028_Media_Controller.md`,
Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new
backend module), documented, and verified against a running dev backend
and a real browser session — see `docs/features/028_Media_Controller.md`'s
own Definition of Done for the complete file list and verification
results. **Closes Phase 5.**
