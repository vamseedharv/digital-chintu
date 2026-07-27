import { createContext } from 'react'

// A single, source-agnostic "what's currently playing" snapshot — the
// shape both Spotify's backend-reported state and YouTube's client-only
// state normalize into for the unified widgets (NowPlayingTile,
// MediaPage) to render identically regardless of which source produced
// it. Mirrors backend/app/domain/media.py's own NowPlaying dataclass;
// `controls` is the frontend-side counterpart of that module's
// `supports_*` flags — a control is present only if the active source
// can actually perform it (YouTube offers only `stop`, since this app
// has no wiring for real IFrame Player play/pause/skip control — see
// docs/features/028_Media_Controller.md's own "Architecture" section).
export interface NowPlayingInfo {
  sourceId: string
  sourceLabel: string
  title: string
  subtitle: string | null
  artworkUrl: string | null
  isPlaying: boolean
  // A embeddable player URL, when the source has one (YouTube's IFrame
  // Player embed) — `null` for a source with no in-browser player at
  // all (Spotify plays on the user's own Spotify app/device, not in
  // this app). routes/MediaPage.tsx uses this to decide between
  // rendering a real <iframe> or a bigger artwork-plus-controls layout.
  embedUrl: string | null
}

export interface MediaControls {
  play?: () => void
  pause?: () => void
  next?: () => void
  previous?: () => void
  stop?: () => void
}

// YouTube's own "now playing" is entirely client-side (the embedded
// IFrame player has no backend counterpart at all — see
// backend/app/domain/media.py's own docstring for why `026_YouTube`
// doesn't implement the backend `MediaSource` interface) — this is the
// one piece of cross-component state this feature needs: YouTubeWidget
// writes it when a result is selected/deselected, and the unified
// now-playing hook (src/api/useNowPlaying.ts) reads it.
export interface YouTubeNowPlaying {
  videoId: string
  title: string
  thumbnailUrl: string | null
}

export interface MediaControllerContextValue {
  youtubeNowPlaying: YouTubeNowPlaying | null
  setYoutubeNowPlaying: (value: YouTubeNowPlaying | null) => void
}

export const MediaControllerContext = createContext<MediaControllerContextValue | undefined>(
  undefined,
)
