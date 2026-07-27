# 052 Photo Frame

Status: **implemented** — see
[docs/features/027_Photo_Frame.md](../../features/027_Photo_Frame.md)
for the full design rationale (the Phase 5 secrets-story precondition
check, and the local-directory-vs-Google-Photos provider analysis,
including a verified March 2025 Library API restriction that makes
Google Photos non-viable for this feature's obvious use case). This
document is the domain-area reference; the feature doc is the
authoritative "why."

## Purpose

Give the assistant a slideshow/ambient display mode on the Dashboard,
sourced from a local directory of images — no account, no external API
required for the core feature. Fifth Phase 5 (Media & Info) feature,
after `051_YouTube` — `028_Media_Controller` (no SDS doc of its own yet)
remains open, so this does not yet close the phase.

## Context

The brief's precondition asked about Phase 5's secrets story only if
pulling from a remote source (e.g. Google Photos) — this feature ships
local-file support only, so no secret/OAuth mechanism is consumed here
at all. Reuses the already-existing `photo_frame_enabled` Setting (from
`007_Dashboard`) for the on/off toggle; this feature makes what's
*underneath* that toggle real, rather than introducing a new Setting of
its own.

## User Stories

- As a user, I point `PHOTO_FRAME_DIRECTORY` at a folder of my own
  photos and see them rotate on the Dashboard.
- As a user, I expand the panel to a fullscreen slideshow.
- As a user who hasn't configured a directory, the Dashboard tile shows
  a friendly hint, and every other feature works exactly as before.
- As a developer, every test runs against a real temporary directory or
  a fake provider — never a live external API call (there is none to
  call).

## Functional Requirements

1. `app/domain/photos.py` — `Photo`, `PhotoProviderError`,
   `PhotoProvider` (Protocol).
2. `app/core/photos/local_directory_provider.py` —
   `LocalDirectoryPhotoProvider`: non-recursive directory scan, plus a
   path-traversal-safe `resolve_path()`.
3. `app/services/photo_service.py` — `PhotoService`: resolves
   availability, delegates, raises `PhotoUnavailable` for any failure
   mode (not configured, or the directory read failed) — a directory
   that exists but is empty is a valid, non-error empty result.
4. `PHOTO_FRAME_DIRECTORY`/`PHOTO_FRAME_SLIDE_SECONDS`/
   `PHOTO_FRAME_MAX_PHOTOS` — all env-only; no Setting or Secret at all.
5. `GET /api/v1/photos/status`, `GET /api/v1/photos`,
   `GET /api/v1/photos/{photo_id}/image`.
6. `frontend-dashboard/src/components/dashboard/PhotoFrameSlideshow.tsx`
   — a real, shared slideshow component: auto-advancing rotation with a
   crossfade, used by both the on-page `PhotoFramePanel` and the
   fullscreen `PhotoFramePage`.

## Non-functional Requirements

- Cross platform — `pathlib`, no native dependency; works on Raspberry
  Pi, Linux, Windows, and Docker (a mounted volume) unmodified.
- No paid subscriptions — satisfied unconditionally, more strongly than
  any other Phase 5 feature (no external service of any kind).
- Offline-first: no network call at all in the happy path.
- Fails soft: no directory configured, a missing directory, or an empty
  directory each resolve to a distinct friendly state, never an
  unhandled exception.
- Explicit path-traversal defense in `resolve_path()` — verified by a
  dedicated test using a URL-encoded `../` sequence.

## UI

- Dark mode / light mode: yes, via the existing `--aria-*` design
  tokens every other Aria-surface widget already uses.
- Glassmorphism: the panel/page's existing rounded/bordered/glow-shadow
  containers are unchanged.
- Responsive: `object-cover` fills the container at any size.
- Accessibility: each photo is a real `<img>` with a generic, translated
  (non-empty) `alt` — the photo is this feature's entire content, so
  it's not treated as decorative. `PhotoFramePanel` gained a new
  `sr-only` heading.

## Backend

- FastAPI: `app/api/v1/endpoints/photos.py`.
- Clean Architecture: `app/domain/photos.py` -> `app/services/
  photo_service.py` (-> `app/core/photos/local_directory_provider.py`,
  the concrete adapter) -> consumed by
  `app/api/v1/endpoints/photos.py`.
- Service Layer: `PhotoService`.
- Repository Layer: none — a stateless filesystem read, no persistence.

## Database

None.

## APIs

| Method | Path | Response |
|---|---|---|
| `GET` | `/api/v1/photos/status` | `{"available": bool, "slide_seconds": float}` |
| `GET` | `/api/v1/photos` | `{"photos": [{"id": str}, ...]}` (`503` if unavailable) |
| `GET` | `/api/v1/photos/{photo_id}/image` | raw image bytes (`503` unavailable, `404` not found) |

## WebSocket Events

None — request/response only; rotation is a client-side timer.

## Configuration

`PHOTO_FRAME_DIRECTORY` (env-only, unset by default),
`PHOTO_FRAME_SLIDE_SECONDS` (default 8.0),
`PHOTO_FRAME_MAX_PHOTOS` (default 200) — all env-only, no DB override.
See the feature doc's Configuration section.

## Testing

- **Unit**: `tests/unit/test_local_directory_photo_provider.py`,
  `test_photo_service.py`. Frontend: `PhotoFrameSlideshow.test.tsx`,
  `PhotoFramePanel.test.tsx`.
- **Integration**: `tests/integration/test_photos_api.py` (against real
  `tmp_path` directories). Frontend: `PhotoFramePage.test.tsx`
  (rewritten), `DashboardPage.test.tsx`/`App.test.tsx` (extended).
- **E2E**: not added — see the feature doc's Testing section for why.

## Manual QA

See `docs/features/027_Photo_Frame.md`'s own Manual QA checklist — the
same steps, not duplicated here. Unlike `025_Spotify`/`026_YouTube`,
every step was fully exercisable in this environment (no external
account/API key gap), since the core feature has no external dependency
at all. This pass also caught and fixed a real crossfade bug (a
`requestAnimationFrame`-based fade-in that never fired when the page
wasn't actively compositing frames) — see the feature doc's own Manual
QA section for the full account.

## Claude Code Prompt

Implement this feature end-to-end without breaking previous features.
Update tests, documentation, changelog, and provide a conventional commit
message. *(Fulfilled — see `docs/features/027_Photo_Frame.md`,
Status: Done.)*

## Definition of Done

Production-ready: implemented, tested (100% coverage on every new
backend module), documented, and verified against a running dev backend
and a real browser session with real image files — see
`docs/features/027_Photo_Frame.md`'s own Definition of Done for the
complete file list and verification results.
