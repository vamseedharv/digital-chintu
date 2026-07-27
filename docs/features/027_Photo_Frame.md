# 027 Photo Frame

## Status: Done

A slideshow/ambient display mode on the Dashboard, sourced from a local
directory of images — no account, no OAuth, no external API required
for the core feature. Fifth Phase 5 (Media & Info) feature, after
`026_YouTube` — `028_Media_Controller` remains open, so this does not
yet close the phase.

## Precondition check (Phase 5 secrets story for a remote source)

The brief's precondition: none beyond Phase 5's secrets story if pulling
from a remote photo source (e.g. Google Photos) rather than local files.
**This feature ships local-file support only in this version — no remote
provider was built, so `023_Weather`'s secrets storage is not consumed
here.** The domain layer (`app/domain/photos.py`'s `PhotoProvider`
Protocol) is deliberately generic enough that a future remote provider
could implement the same two methods (`list_photos`/`resolve_path`)
without this protocol changing, satisfying the brief's "remote source is
optional/additive" framing as an available extension point rather than a
shipped implementation. See "Provider decision" below for why building
one now — specifically Google Photos, the obvious first choice — was
verified to be a poor fit, not just out of scope.

## Provider decision — local directory now, Google Photos explicitly deferred

### Chosen: a local directory of image files

- **No account, no OAuth, no API key, no network call at all** — the
  simplest, most universally available source for "a slideshow of the
  household's own photos, already on this machine." Directly satisfies
  the brief's own stated minimum bar ("local files at minimum; no
  external account required for the core feature").
- **Cross-platform for free**: a plain directory scan via Python's
  `pathlib`, no native dependency, works identically on Raspberry Pi,
  Linux, Windows, and Docker (a volume-mounted directory in the
  containerized case).
- **Fully offline-first**: once photos are on disk, the slideshow works
  with zero network dependency — stronger than every other Phase 5
  feature's "fails soft when the network/API is unavailable" posture,
  since there's no network involved at all in the happy path.

### Rejected (deferred, not ruled out forever): Google Photos

Verified against Google's own current developer documentation rather
than assumed viable because it's the obvious first choice for "remote
photo source":

- **Google's Library API scope changes, effective March 31, 2025,
  restrict third-party apps to only `photoslibrary.readonly.appcreateddata`
  — media items the *app itself* created.** `mediaItems.list`,
  `mediaItems.get`, and `mediaItems.batchGet` no longer work against a
  user's actual photo library at all for a third-party app; the
  `photoslibrary.readonly` scope that used to allow it was removed.
- **This makes Google Photos non-viable for this feature's obvious use
  case anyway** — "show my own existing photos" — regardless of
  scope/effort: a user would first have to re-upload their photos
  *through this app* for it to ever see them, which defeats the entire
  point of a "connect your existing Google Photos" integration. This
  isn't a licensing/quota trade-off like `023`/`025`/`026`'s own
  provider decisions; it's a hard functional dead end for the specific
  use case a photo frame needs.
- Building a heavy OAuth integration (mirroring `025_Spotify`'s own
  Authorization Code flow complexity) for a source that can't actually
  read a user's real photo library would be pure scope creep with no
  payoff — directly against "do not implement future features."

Revisit only if Google (or another provider with a genuinely readable
library API — e.g. a self-hosted photo server like Immich, which *does*
expose a real read API) becomes a real option; the `PhotoProvider`
Protocol already accommodates that without a redesign.

## Objective

Give the assistant a real ambient slideshow, fully optional (no
directory configured degrades cleanly), reusing the existing
`photo_frame_enabled` Setting's on/off toggle for whether the
panel/page render at all — this feature makes what's *underneath* that
toggle real.

## Scope

- `GET /api/v1/photos/status`, `GET /api/v1/photos`,
  `GET /api/v1/photos/{photo_id}/image` — list and serve real image
  files from a configured directory.
- A real `PhotoFrameSlideshow` component, shared between the dashboard's
  on-page `PhotoFramePanel` (40% width) and the fullscreen
  `PhotoFramePage` — auto-advancing rotation with a crossfade, dark/light
  theme aware (reuses the same `--aria-*` design tokens every other
  Aria-surface widget already uses).
- Unit + integration tests, including explicit path-traversal-rejection
  coverage for the image-serving endpoint.

## Non-goals

- **No remote provider (Google Photos or otherwise) in this version** —
  see "Provider decision".
- **No manual slideshow controls** (pause/next/previous) — "ambient
  display mode" implies passive viewing; `photoFrame.voiceHints`' "next
  photo"/"pause slideshow" text is the same kind of aspirational voice-
  command hint `dashboard.quickActions`' "Play the news" already is
  elsewhere in this app — no actual intent is wired up, consistent with
  every prior Phase 5 feature's own undelivered voice hints.
- **No recursive subdirectory scanning, no albums/tagging/EXIF-based
  sorting or captioning** — a flat folder of images, sorted by filename,
  is the entire feature surface.
- **No new DB table, no WebSocket events** — a stateless filesystem read,
  request/response only (the rotation timer is entirely client-side).

## Non-functional Requirements

- Cross platform: pure `pathlib`, no native dependency; a Docker
  deployment mounts the directory as a volume.
- No paid subscriptions — satisfied unconditionally (no external service
  of any kind is involved).
- Offline-first: stronger than every other Phase 5 feature — no network
  call in the happy path at all.
- Fails soft: no directory configured, a missing/unreadable directory,
  or a genuinely empty directory each resolve to a distinct, friendly
  UI state (unavailable / error / empty), never an unhandled exception.
- **Path traversal is explicitly defended against**: `resolve_path()`
  resolves both the configured directory and the requested candidate
  path, then requires the candidate be `relative_to` the resolved base
  — this also correctly rejects the classic `Path.__truediv__` gotcha
  where joining an *absolute* `photo_id` silently discards the
  configured base entirely (verified by a dedicated integration test
  using a URL-encoded `../` sequence).

## UI

- Dark mode / light mode: yes — `PhotoFrameSlideshow` renders inside the
  existing Aria kiosk surface's own `--aria-*` CSS custom properties
  (already proven dark/light-reactive by every prior widget), not new
  theme work.
- Glassmorphism: the panel/page's existing rounded-corner, bordered,
  glow-shadowed containers are unchanged — only the content inside them
  is now real.
- Responsive: `object-cover` fills the panel's fixed aspect at any tile
  width, and the fullscreen page's `aspect-video` container at any
  viewport size.
- Accessibility: each photo renders as a real `<img>` with a generic,
  translated `alt` ("Photo frame slideshow image") — deliberately *not*
  empty/decorative alt, unlike album art elsewhere in this app, since
  the photo is this feature's entire content, not an accent to other
  information; a screen reader user should at least know a photo is
  showing even without a per-file description. `PhotoFramePanel` gained
  a new `sr-only` `<h2>` heading (replacing a purely decorative caption
  that would otherwise sit permanently overlaid on real photos) so
  screen-reader users navigating by heading don't skip this panel
  silently.

## Backend Design

- `app/domain/photos.py`: `Photo`, `PhotoProviderError`, `PhotoProvider`
  Protocol — pure contract, no filesystem coupling.
- `app/core/photos/local_directory_provider.py`:
  `LocalDirectoryPhotoProvider` — the only real adapter, non-recursive
  top-level directory scan + path-traversal-safe resolution.
- `app/services/photo_service.py`: `PhotoService`/`PhotoUnavailable` —
  mirrors `WeatherService`'s shape, including News's "an empty result is
  valid, not an error" precedent for a directory that exists but has no
  photos yet.
- `app/api/v1/endpoints/photos.py`: status (also reports the configured
  slide interval, since the frontend's timer needs it), list, and
  image-serving endpoints. No `Depends(get_secrets_service)`/
  `Depends(get_settings_service)` anywhere — unlike every other Phase 5
  feature, nothing here is Secret- or Setting-backed.
- `app/main.py`: constructs one `PhotoService` (wrapping one
  `LocalDirectoryPhotoProvider`, or `None` if unconfigured) once at
  startup — the directory path is env-only, so (like
  `SearxngSearchProvider`'s fixed `base_url`) it's resolved once, not
  per-request.

## Database

None — a stateless filesystem read.

## APIs

| Method | Path | Response | Notes |
|---|---|---|---|
| `GET` | `/api/v1/photos/status` | `{"available": bool, "slide_seconds": float}` | |
| `GET` | `/api/v1/photos` | `{"photos": [{"id": str}, ...]}` | `503` if unavailable. |
| `GET` | `/api/v1/photos/{photo_id}/image` | raw image bytes | `503` if unavailable, `404` if the id doesn't resolve (including any path-traversal attempt). |

## WebSocket Events

None — request/response only; the rotation timer lives entirely in the
frontend (`usePhotoFrame.ts`), paced by the `slide_seconds` value the
status endpoint reports.

## Configuration

- `PHOTO_FRAME_DIRECTORY` (env-only, unset by default — the feature is
  disabled until set). Independent of the already-existing
  `photo_frame_enabled` Setting, which only controls whether the
  Dashboard shows the panel/page at all.
- `PHOTO_FRAME_SLIDE_SECONDS` (env-only, default 8.0, 1.0-300.0).
- `PHOTO_FRAME_MAX_PHOTOS` (env-only, default 200, 1-1000).

## Testing

- **Unit**: `test_local_directory_photo_provider.py` (12 tests — sorted
  listing, case-insensitive extensions, skips non-image files and
  subdirectories, raises on a missing directory, empty-directory
  handling, correct-path resolution, unknown id, relative `../`
  traversal rejection, absolute-path-id rejection, non-image rejection,
  directory-as-id rejection), `test_photo_service.py` (10 tests —
  availability, listing/truncation/failure wrapping, empty-list
  pass-through, path resolution pass-through/not-configured). Frontend:
  `PhotoFrameSlideshow.test.tsx` (6 tests, including fake-timer-driven
  rotation-advance and loop-back-to-first tests),
  `PhotoFramePanel.test.tsx` (3 tests, including the new `sr-only`
  heading).
- **Integration**: `test_photos_api.py` (11 tests, exercised against
  real `tmp_path` directories rather than a fake provider — no network
  call is involved so there's nothing to mock — including a dedicated
  URL-encoded `../` traversal-rejection test and OpenAPI schema
  coverage). Frontend: `PhotoFramePage.test.tsx` (rewritten — unavailable/
  configured/disabled states), `DashboardPage.test.tsx`/`App.test.tsx`
  (extended with a URL-aware `/photos/status` stub and a
  real-photo-renders assertion).
- **E2E**: not added, consistent with every prior Phase 5 feature's own
  choice.

## Manual QA

1. With `PHOTO_FRAME_DIRECTORY` unset, load the Dashboard — confirm the
   Photo Frame panel shows the "No photos configured yet" hint, and
   every other widget works normally.
2. Check `GET /api/v1/photos/status` directly — confirm
   `{"available": false, "slide_seconds": 8.0}`.
3. Point `PHOTO_FRAME_DIRECTORY` at a real folder containing several
   image files, restart the backend — confirm `GET /api/v1/photos/status`
   now reports `available: true`, and `GET /api/v1/photos` lists them.
4. Load the Dashboard — confirm the panel shows a real photo, crossfades
   to the next one after the configured interval, and loops back to the
   first after the last.
5. Click the expand button — confirm the fullscreen `/photo-frame` page
   shows the same rotating slideshow at full size.
6. Toggle dark/light theme — confirm both panel and fullscreen page
   render correctly in each.
7. Turn `photo_frame_enabled` off in Settings — confirm `/photo-frame`
   shows the existing "turned off" EmptyState instead of the slideshow
   (this gate was pre-existing and untouched by this feature).
8. Request `GET /api/v1/photos/..%2F..%2Fsome-file/image` directly —
   confirm `404`, not the traversed file's contents.
9. Point the directory at an empty folder — confirm the panel shows "No
   photos found" rather than erroring.

Performed against a scratch-port `uvicorn` instance, a real temporary
directory containing several real image files, and a real browser
session against the Vite dev server — no external account or network
dependency was needed for any step, unlike `025_Spotify`/`026_YouTube`'s
own manual QA gaps. All nine steps were exercised directly, including
both the "misconfigured" case (directory deleted out from under an
already-running backend, correctly surfacing as "Could not load
photos." rather than crashing) and the "empty" case (an existing-but-
empty directory, correctly showing the distinct "No photos found"
message).

**A real bug was caught during this pass, not by the automated test
suite**: the crossfade's initial implementation used
`requestAnimationFrame` to flip a newly-mounted `<img>` from invisible
to visible on the next paint. In this environment's Browser pane (not
being actively displayed/composited), `requestAnimationFrame` never
fired at all, leaving every photo stuck at `opacity: 0` — invisible —
despite loading successfully. This wasn't just a test-environment
quirk to shrug off: real browsers routinely suspend `requestAnimationFrame`
for a backgrounded, minimized, or otherwise non-visible tab, which is
exactly the situation an "ambient display" kiosk screen can end up in
(screen-saver interaction, a browser losing focus, etc.) — the bug
would have reproduced for a real user too, just less obviously. Fixed
by switching to the `<img>` element's own `onLoad` event (plus a ref
callback checking `.complete` at mount time, covering the case where a
cached image finishes loading before React attaches the `onLoad`
listener) — neither depends on the page actively compositing frames.
Re-verified in the browser after the fix: `opacity` correctly reaches
`1` for every rotation, in both light and dark theme. See
`components/dashboard/PhotoFrameSlideshow.tsx`'s own comments for the
full reasoning.

## Acceptance Criteria

- Works on Raspberry Pi, Linux, Windows, and Docker (a mounted volume in
  the Docker case).
- Dark and light themes supported (verified against the existing
  `--aria-*` token system, not new theme work).
- No paid services required — satisfied unconditionally, and more
  strongly than any other Phase 5 feature (no external service of any
  kind is involved in the core feature).
- Feature is independently testable, with the core app fully functional
  when this feature is unconfigured.

## Definition of Done

- `backend/app/domain/photos.py`,
  `app/core/photos/local_directory_provider.py`,
  `app/services/photo_service.py`,
  `app/api/v1/endpoints/photos.py` (registered in `router.py`),
  `app/main.py` (constructs `app.state.photo_service`),
  `app/core/config.py` (three new settings). No changes needed to
  `app/domain/settings.py`/`app/services/settings_service.py`/
  `app/api/v1/endpoints/settings.py`/`app/api/v1/deps.py` — this feature
  introduced no new Setting or Secret and needed no new dependency
  function.
- Frontend: `frontend-dashboard/src/api/photos.ts`/`usePhotoFrame.ts`,
  `components/dashboard/PhotoFrameSlideshow.tsx` (new, shared),
  `components/dashboard/PhotoFramePanel.tsx` and
  `routes/PhotoFramePage.tsx` (both rewritten to render real content
  instead of a decorative placeholder); i18n keys added/removed
  (English + Spanish) — the old always-visible placeholder captions
  (`dashboard.photoFrame.rotating`/`.voiceHint`, `photoFrame.placeholder`)
  were dead once replaced and removed rather than left orphaned.
- Backend tests: `test_local_directory_photo_provider.py`,
  `test_photo_service.py` (unit — 100% coverage on every new module),
  `test_photos_api.py` (integration) — 33 new tests; full suite at 1018
  passed (9 pre-existing environment-dependent voice-extras failures,
  the same ones documented since `015`/`016`/.../`026` — not a
  regression introduced here). Frontend: `PhotoFrameSlideshow.test.tsx`,
  `PhotoFramePanel.test.tsx`, rewritten `PhotoFramePage.test.tsx`,
  extended `DashboardPage.test.tsx`/`App.test.tsx` — full suite at 271
  passed across 45 files.
- `make lint && make test` green (backend `ruff`/`mypy`/`import-linter`;
  frontend `eslint`/`tsc`; both test suites).
- Manual QA performed against a running dev backend, a real temporary
  directory of real image files, and a real browser session — no
  external account/network gap this time, unlike `025`/`026`.
- `docs/SDS/05_Media/052_Photo_Frame.md` fleshed out. `ROADMAP.md`'s
  Phase 5 entry updated (`028_Media_Controller` still open).
  `CHANGELOG.md` updated.
- `docs/architecture/06_SECURITY.md` unchanged — this feature stores no
  secret and needed no new entry there; its own path-traversal defense
  is documented in this doc's own Non-functional Requirements instead,
  the same "document the security-relevant design decision in the
  feature's own doc when it doesn't touch the shared secrets mechanism"
  precedent already implicit in how `022_Google_Calendar` handled its
  own non-Secret credential shape.

## Sources

- `023_Weather`'s "verify current terms before committing" discipline
  and `026_YouTube`'s "Provider decision" structure — the direct
  template for this feature's own Google Photos deferral writeup.
- Google's own Photos APIs release notes and "Access app-created media
  items" developer documentation (`developers.google.com/photos/`),
  fetched and verified directly for the March 2025 scope-restriction
  details, rather than assumed from general reputation.
- `024_News`'s "an empty result is valid, not an error" precedent — the
  direct template for `PhotoService`'s own empty-directory handling.

## Git

Branch `feature/027-photo-frame` (on top of `feature/026-youtube`).
Conventional commits. `CHANGELOG.md` updated.
