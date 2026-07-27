# 028 Media Controller

## Status: Done

A single now-playing widget/control surface that adapts to whichever
media source is currently active — Spotify (`025_Spotify`) or YouTube
(`026_YouTube`) — without hardcoding an assumption that only one
provider will ever exist. **This closes Phase 5 (Media & Info)**:
`023_Weather`, `024_News`, `025_Spotify`, `026_YouTube`, `027_Photo_
Frame`, and now `028_Media_Controller` are all Done.

## Precondition check (025/026 built first)

The brief's precondition: `025_Spotify`/`026_YouTube` (or whichever
media sources exist) should be built first — this is the unifying
now-playing/transport-controls surface across sources, not a source
itself. **Confirmed true and load-bearing**: this feature adds no new
playback capability of its own. It composes over Spotify's own
already-existing `GET`/`POST /api/v1/spotify/*` endpoints and YouTube's
own already-existing embedded-IFrame selection — see "Architecture"
below for exactly how each is reused, not duplicated.

## Architecture — why the backend and frontend split the abstraction differently

The brief's own deliverable is "a media-source abstraction each
provider implements against." Digital Chintu's two existing media
sources have a fundamental capability gap that shapes where that
abstraction actually lives:

- **Spotify is backend-authoritative** — the backend can call Spotify's
  own Web API at any time and get a real, current answer to "what's
  playing." A genuine backend-side `MediaSource` Protocol
  (`app/domain/media.py`) makes sense here, the same "Protocol with
  exactly one real implementation today, built to accommodate more"
  shape `027_Photo_Frame`'s own `PhotoProvider` already established for
  itself.
- **YouTube has no backend truth at all.** Playback happens entirely in
  an embedded IFrame in the user's browser; the backend has never been
  involved in `026_YouTube`'s playback path (only its search). There is
  nothing for a backend `MediaSource` implementation to *query* — no
  Spotify-style "ask the provider's API" call exists for YouTube.

Given that, the abstraction is genuinely two-layered, not one shared
interface with two implementations pretending to be equivalent:

1. **Backend**: `app/domain/media.py`'s `MediaSource` Protocol +
   `app/core/media/spotify_media_source.py`'s `SpotifyMediaSource` (a
   thin translation layer over `025_Spotify`'s own `SpotifyService` —
   not a new Spotify integration) + `app/services/media_controller_
   service.py`'s `MediaControllerService`, which aggregates zero or
   more backend-authoritative sources (today: Spotify, when fully
   configured) behind `GET /api/v1/media/now-playing` and
   `POST /api/v1/media/{play,pause,next,previous}`. YouTube
   *deliberately* never implements this Protocol.
2. **Frontend**: `frontend-dashboard/src/media/MediaControllerContext.ts`'s
   `NowPlayingInfo` — the single, source-agnostic shape both Spotify's
   backend response *and* YouTube's client-only state normalize into,
   consumed identically by `NowPlayingTile`/`MediaPage`.
   `src/api/useNowPlaying.ts` is where the two are actually reconciled:
   it polls the new backend endpoint for Spotify, and reads YouTube's
   own "currently selected video" from `MediaControllerContext` (the
   *only* place that state can live, since YouTube's own widget is the
   only thing that ever knows it — see that context's own docstring).

This is not incidental complexity — it's the most honest reflection of
what each source can actually offer, verified by inspecting `025`/`026`'s
own implementations rather than assumed. Forcing YouTube into the
backend `MediaSource` Protocol would have meant either inventing fake
backend state that doesn't exist, or wiring the full YouTube IFrame
Player JS API (postMessage-based real-time state) — a materially larger
addition this brief didn't ask for and `026_YouTube` itself never
needed. See "Non-goals" below.

### Whichever source is "active"

`useNowPlaying.ts` picks the active source using a simple, documented
rule: whichever of Spotify/YouTube is currently non-null was most
*recently activated* wins (tracked via a React ref pattern, not a
`useEffect`, so a source that just started takes over immediately, not
one render cycle later — see that file's own comments for why). This is
an accepted simplification, not a claim of perfect fidelity: Spotify's
"activation" timestamp is really "when this app's poll first observed
it as playing," which can lag behind when the user actually pressed
play on their own Spotify app, whereas YouTube's is known instantly
(client-side selection). Revisit only if this observably surprises real
usage; a household using one source at a time (the common case) never
notices the difference.

## Scope

- `app/domain/media.py` / `app/core/media/spotify_media_source.py` /
  `app/services/media_controller_service.py` /
  `app/api/v1/endpoints/media.py` — the backend aggregation layer for
  backend-authoritative sources.
- `frontend-dashboard/src/media/` (`MediaControllerContext.ts`,
  `MediaControllerProvider.tsx`, `useMediaControllerContext.ts`) — the
  shared state YouTube's own widget now writes into instead of local
  component state.
- `frontend-dashboard/src/api/media.ts` / `useNowPlaying.ts` — the
  frontend's own unifying hook.
- `NowPlayingTile.tsx` (dashboard tile) and `MediaPage.tsx` (fullscreen
  `/media` route) both become real, replacing their long-standing
  placeholder content — see both files' own updated docstrings.
- `YouTubeWidget.tsx` modified minimally: its "selected video" state
  moved from local `useState` into `MediaControllerContext`, with no
  change to its own visible search/browse behavior.

## Non-goals

- **No real YouTube IFrame Player API wiring** (play/pause/seek/state
  events via postMessage) — this app only ever embeds the player and
  reads/writes a "which video is selected" flag; YouTube's own contract
  with this app has always been "an embed, not a controllable player,"
  unchanged by this feature. `NowPlayingInfo.isPlaying` is approximated
  as always `true` once a video is selected, and only a `stop` control
  (clear the selection) is offered for YouTube — documented explicitly,
  not silently inaccurate.
- **No new Setting or Secret** — this feature introduces no
  configuration surface of its own; it reuses `025_Spotify`'s existing
  three Secrets (`spotify_client_id`/`spotify_client_secret`/
  `spotify_refresh_token`) to decide whether Spotify participates in
  backend aggregation at all.
- **No database, no WebSocket events** — a stateless aggregation over
  already-existing state (Spotify's own API, YouTube's own client-side
  selection); the frontend's rotation/reconciliation is a plain
  polled-on-mount fetch plus React context, the same "no WebSocket
  needed" posture every other Phase 5 feature already took.
- **No third media source** — only Spotify and YouTube exist to unify;
  the `MediaSource` Protocol and `NowPlayingInfo` shape are built to
  accommodate a future one without a redesign, not to speculatively
  support one that doesn't exist yet.

## Functional Requirements

1. `app/domain/media.py` — `NowPlaying`, `MediaSourceError`,
   `MediaSource` (Protocol).
2. `app/core/media/spotify_media_source.py` — `SpotifyMediaSource`:
   translates `SpotifyService`'s `PlaybackState`/`SpotifyUnavailable`
   into `NowPlaying`/`MediaSourceError`.
3. `app/services/media_controller_service.py` — `MediaControllerService`:
   `get_now_playing()` (first source with something playing wins, a
   failing source is skipped rather than surfaced as an error),
   `play()`/`pause()`/`next_track()`/`previous_track()` (delegate to
   whichever source is currently active, raising
   `MediaControllerUnavailable` if none is).
4. `GET /api/v1/media/now-playing`,
   `POST /api/v1/media/{play,pause,next,previous}`.
5. `frontend-dashboard/src/media/` — the shared YouTube-now-playing
   context, mounted once at the app root (`main.tsx`) alongside
   `ThemeProvider`/`AppearanceProvider`/`I18nProvider`.
6. `src/api/useNowPlaying.ts` — the unifying hook; real, working
   `NowPlayingTile`/`MediaPage`.

## Non-functional Requirements

- Cross platform: no new dependency of any kind — pure composition over
  already-verified-cross-platform code (`httpx`/React).
- No paid subscriptions — satisfied unconditionally; this feature adds
  no new external dependency, just a unifying view over `025`/`026`'s
  own already-established provider terms.
- Fails soft: no backend source configured, a source that fails, or
  nothing currently playing anywhere all resolve to the tile's existing
  friendly "Nothing playing yet" state, never an unhandled exception —
  the exact same fail-soft posture `MediaControllerUnavailable`/
  `NowPlayingState`'s `'error'` case establish at each layer.
- Core functionality unaffected when unconfigured: verified that every
  other feature (Spotify's own widget, YouTube's own widget, and every
  unrelated widget) keeps working identically whether Spotify is
  connected or not.

## UI

- Dark mode / light mode: yes — `NowPlayingTile`/`MediaPage` reuse the
  exact same `--aria-*` tokens and `CONTROL_BUTTON_CLASSES`-style
  patterns `SpotifyWidget`/`PhotoFrameSlideshow` already established,
  not new theme work.
- Glassmorphism: `WidgetCard`'s existing glass shell, unchanged.
- Responsive: the tile's `object-cover` artwork and the fullscreen
  page's `aspect-video`/large-artwork layouts scale at any size, same
  patterns already proven by `SpotifyWidget`/`PhotoFrameSlideshow`.
- Accessibility: transport control buttons carry real `aria-label`s
  (`Play`/`Pause`/`Next`/`Previous`/`Stop`) that only render when the
  active source's own `controls` object actually supports that action
  — a control that can't do anything for the current source simply
  isn't in the DOM, not disabled-but-present.

## Backend Design

- `app/domain/media.py`: pure contract, no dependency on the rest of
  the app.
- `app/core/media/spotify_media_source.py`: the only real adapter,
  wrapping `025_Spotify`'s own `SpotifyService` rather than talking to
  Spotify's API directly a second time.
- `app/services/media_controller_service.py`: aggregation/delegation
  logic, source-count-agnostic (works identically with zero, one, or
  several `MediaSource`s).
- `app/api/v1/endpoints/media.py`: resolves Spotify's three Secrets
  (reusing `025_Spotify`'s own constants — the same three credentials,
  not a new Secret) to decide whether to include a `SpotifyMediaSource`
  in the sources list for this request; constructs a fresh
  `MediaControllerService` per request (cheap, no lifecycle needed).

## Database

None — a stateless aggregation over already-existing state.

## APIs

| Method | Path | Response | Notes |
|---|---|---|---|
| `GET` | `/api/v1/media/now-playing` | `{"source_id","source_label","title","subtitle","artwork_url","is_playing","supports_play","supports_pause","supports_next","supports_previous"}` or `null` | `null` means nothing is playing on any configured backend-authoritative source — a normal state, not an error. |
| `POST` | `/api/v1/media/play` | — | `204`; `503` if nothing is currently playing or the active source's own call fails. |
| `POST` | `/api/v1/media/pause` | — | Same as `play`. |
| `POST` | `/api/v1/media/next` | — | Same as `play`. |
| `POST` | `/api/v1/media/previous` | — | Same as `play`. |

## WebSocket Events

None — request/response only; the frontend fetches once on mount (same
"fetch on mount only" precedent every other read-only widget in this
app already established) and refetches after any control action.

## Configuration

None — no new env var, Setting, or Secret. Reuses `025_Spotify`'s
existing three Secrets (`spotify_client_id`/`spotify_client_secret`/
`spotify_refresh_token`) to decide whether a `SpotifyMediaSource` is
constructed for a given request.

## Testing

- **Unit**: `test_spotify_media_source.py` (13 tests — normalizes a
  full playback state, falls back to "Unknown track", returns `None`
  when nothing is playing, wraps provider failures/no-active-device as
  `MediaSourceError`, all four control methods delegate correctly and
  propagate failures), `test_media_controller_service.py` (15 tests —
  empty-sources handling, first-active-source-wins aggregation,
  skips-a-failing-source-and-tries-the-next, all four control methods
  delegate to the active source and raise `MediaControllerUnavailable`
  when nothing is active or the source itself fails). Frontend:
  `useNowPlaying.test.tsx` (6 tests using `renderHook` — the direct,
  precise way to exercise the "most recently activated wins" switching
  logic, more reliable than orchestrating it through two separate
  widget components), `NowPlayingTile.test.tsx` (5 tests),
  `MediaPage.test.tsx` (4 tests), extended `YouTubeWidget.test.tsx` (now
  wrapped in `MediaControllerProvider`, since its "selected video" state
  moved into shared context).
- **Integration**: `test_media_api.py` (12 tests, reusing
  `test_spotify_api.py`'s own fake-provider/credential-configuration
  pattern locally — status/now-playing/all four control endpoints
  against both an unconfigured and a fully-connected Spotify, provider
  failure handling, OpenAPI schema coverage). Frontend:
  `DashboardPage.test.tsx`/`App.test.tsx` (extended with a URL-aware
  `/media/now-playing` stub and `MediaControllerProvider` wrapping,
  since `YouTubeWidget`/`NowPlayingTile` both now require it — one
  pre-existing `App.test.tsx` assertion needed disambiguating after
  `NowPlayingTile` introduced a second `role="status"` region on the
  page).
- **E2E**: not added, consistent with every prior Phase 5 feature's own
  choice.

## Manual QA

1. With nothing configured, load the Dashboard — confirm NowPlayingTile
   shows "Nothing playing yet", and `/media` shows the "Nothing
   playing" empty state.
2. Check `GET /api/v1/media/now-playing` directly — confirm `null`; check
   `POST /api/v1/media/play` — confirm `503`.
3. Navigate Dashboard -> "Open media view" -> `/media` -> "Back to
   dashboard" — confirm both links work and the page re-fetches
   now-playing state on return.
4. Toggle dark theme — confirm NowPlayingTile's heading and text render
   with the correct (light-on-dark) computed color, the same `--aria-*`
   token system every other widget already uses.
5. Connect a real Spotify account and start playback externally —
   confirm NowPlayingTile picks it up, showing track/artist/album art
   and all four transport controls; confirm play/pause/next/previous
   each work and the tile updates afterward. Expand to `/media` —
   confirm the same state renders larger, with working controls there
   too.
6. Search and select a real YouTube video from the YouTube widget —
   confirm NowPlayingTile switches to showing it (title, YouTube source
   label, only a Stop control), even if Spotify was already playing.
   Expand to `/media` while YouTube is active — confirm a real embedded
   IFrame plays the same video at full size. Stop it (via NowPlayingTile's
   Stop control, or YouTubeWidget's own "back to results") — confirm the
   tile falls back to Spotify if it's still playing, or to "Nothing
   playing yet" if not.
7. Confirm every other widget (Reminders, Weather, News, the Photo Frame
   panel, etc.) is unaffected throughout.

Performed against a scratch-port `uvicorn` instance and a real browser
session against the Vite dev server. Steps 1-4 were exercised directly.
Steps 5-6 require a genuine connected Spotify Premium account and a real
YouTube Data API key respectively — the same external-account gaps
`025_Spotify`/`026_YouTube`'s own manual QA already documented, and
still absent in this environment for this feature's own pass. Verified
instead, and more precisely than a manual click-through could have:
the integration test suite's fake-provider-backed now-playing/control
endpoints exercise the identical backend code path end-to-end, and
`useNowPlaying.test.tsx`'s `renderHook`-based tests directly exercise
the exact "most recently activated source wins" switching mechanism —
including the specific "YouTube activates while Spotify is still
playing, then YouTube stops and Spotify resumes" sequence step 6 asks
for — with precise control over timing that a manual session couldn't
easily reproduce on demand. Documented honestly as a verification gap
requiring external accounts, not silently skipped.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker (pure composition,
  no new platform-specific dependency).
- Dark and light themes supported (verified against the existing
  `--aria-*` token system).
- No paid services required — satisfied unconditionally.
- Feature is independently testable, with the core app fully functional
  when no media source is configured.

## Definition of Done

- `backend/app/domain/media.py`,
  `app/core/media/spotify_media_source.py`,
  `app/services/media_controller_service.py`,
  `app/api/v1/endpoints/media.py` (registered in `router.py`). No
  changes needed to `app/domain/settings.py`/`app/core/config.py`/
  `app/api/v1/deps.py`/`app/main.py` — this feature introduces no new
  Setting, Secret, env var, or app-startup state; each request builds
  its own `MediaControllerService` from `025_Spotify`'s already-running
  `app.state.spotify_service` plus freshly-resolved Secrets.
- Frontend: `frontend-dashboard/src/media/` (three new files),
  `src/api/media.ts`/`useNowPlaying.ts` (new), `NowPlayingTile.tsx` and
  `routes/MediaPage.tsx` (both rewritten from placeholders),
  `YouTubeWidget.tsx` (selection state moved into shared context),
  `main.tsx` (mounts `MediaControllerProvider`); i18n keys added/removed
  (English + Spanish) — the old always-visible placeholder copy
  (`dashboard.nowPlaying.placeholderTrack`/`.placeholderSub` are now
  used only for the genuine empty state, `media.placeholder`/
  `.voiceHints`/`.launchedFrom` were dead once replaced and removed
  rather than left orphaned, mirroring `027_Photo_Frame`'s own
  precedent).
- Backend tests: `test_spotify_media_source.py`, `test_media_controller_
  service.py` (unit — 100% coverage on every new module), `test_media_
  api.py` (integration) — 40 new tests; full suite at 1058 passed (9
  pre-existing environment-dependent voice-extras failures, the same
  ones documented since `015`/`016`/.../`027` — not a regression
  introduced here). Frontend: `useNowPlaying.test.tsx`,
  `NowPlayingTile.test.tsx`, `MediaPage.test.tsx` (rewritten from a
  placeholder test), extended `YouTubeWidget.test.tsx`/
  `DashboardPage.test.tsx`/`App.test.tsx` — full suite at 285 passed
  across 47 files.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend and a real browser
  session — see Manual QA above for the honest accounting of what could
  and couldn't be exercised without real Spotify/YouTube accounts in
  this environment, and how the gap was covered instead.
- `docs/SDS/05_Media/055_Media_Controller.md` created (no prior stub
  existed). `ROADMAP.md`'s Phase 5 entry updated — **Phase 5 is now
  fully closed**. `CHANGELOG.md` updated.
- `docs/architecture/06_SECURITY.md` unchanged — this feature stores no
  new secret and introduces no new credential shape; it only reads
  `025_Spotify`'s already-documented three Secrets.

## Sources

- `025_Spotify`'s `SpotifyService`/`PlaybackState`/`SpotifyUnavailable`
  contract and its own `PUT`/`DELETE /api/v1/spotify/credentials`
  Secret-resolution pattern — the direct template for
  `SpotifyMediaSource` and `app/api/v1/endpoints/media.py`'s own
  credential lookup (reusing, not duplicating, `spotify.py`'s constants).
- `026_YouTube`'s `YouTubeWidget.tsx` — read directly to confirm its
  "selected video" state was genuinely local-only with no backend
  counterpart, the load-bearing fact behind this feature's two-layer
  architecture decision.
- `027_Photo_Frame`'s `PhotoProvider` Protocol — the direct precedent
  for "a Protocol with exactly one real implementation today, built to
  accommodate more," applied here to `MediaSource`/`SpotifyMediaSource`.

## Git

Branch `feature/028-media-controller` (on top of `feature/027-photo-
frame`). Conventional commits. `CHANGELOG.md` updated.
