import { useCallback, useEffect, useRef, useState } from 'react'
import { fetchNowPlaying, nextMedia, pauseMedia, playMedia, previousMedia } from './media'
import type { NowPlayingResponse } from './media'
import { useMediaControllerContext } from '../media/useMediaControllerContext'
import type { MediaControls, NowPlayingInfo } from '../media/MediaControllerContext'

export type NowPlayingState =
  { kind: 'loading' } | { kind: 'success'; nowPlaying: NowPlayingInfo | null } | { kind: 'error' }

export interface UseNowPlayingResult {
  state: NowPlayingState
  controls: MediaControls
}

function toInfo(data: NowPlayingResponse): NowPlayingInfo {
  return {
    sourceId: data.source_id,
    sourceLabel: data.source_label,
    title: data.title,
    subtitle: data.subtitle,
    artworkUrl: data.artwork_url,
    isPlaying: data.is_playing,
    // No backend-authoritative source ships an in-browser player today
    // (Spotify plays on the user's own app/device) — see
    // NowPlayingInfo's own docstring.
    embedUrl: null,
  }
}

type BackendState =
  { kind: 'loading' } | { kind: 'success'; data: NowPlayingResponse | null } | { kind: 'error' }

// The unifying hook behind NowPlayingTile/MediaPage (028_Media_
// Controller): reconciles Spotify's backend-reported state (polled via
// GET /api/v1/media/now-playing, an already-normalized, source-agnostic
// shape — see backend/app/domain/media.py) with YouTube's client-only
// state (read from MediaControllerContext, since no backend truth
// exists for it at all). Whichever source the user started *most
// recently* wins when both are active — tracked via refs updated
// during render (React's own documented "storing information from
// previous renders" pattern: reading and writing a ref inline, guarded
// by a comparison against the previously-seen value, so it stays
// correct even under Strict Mode's double-invoked renders) rather than
// a `useEffect`, since an effect-based timestamp update would lag one
// render behind the actual switch — exactly the case that matters most
// here (the user just started a new source and expects it to take over
// immediately, not on the next unrelated re-render).
export function useNowPlaying(): UseNowPlayingResult {
  const { youtubeNowPlaying, setYoutubeNowPlaying } = useMediaControllerContext()
  const [backendState, setBackendState] = useState<BackendState>({ kind: 'loading' })
  const [refreshIndex, setRefreshIndex] = useState(0)

  const refetch = useCallback(() => setRefreshIndex((n) => n + 1), [])

  useEffect(() => {
    let cancelled = false
    setBackendState({ kind: 'loading' })

    fetchNowPlaying()
      .then((data) => {
        if (!cancelled) setBackendState({ kind: 'success', data })
      })
      .catch(() => {
        if (!cancelled) setBackendState({ kind: 'error' })
      })

    return () => {
      cancelled = true
    }
  }, [refreshIndex])

  const backendData = backendState.kind === 'success' ? backendState.data : null
  const backendInfo: NowPlayingInfo | null = backendData ? toInfo(backendData) : null
  const youtubeInfo: NowPlayingInfo | null = youtubeNowPlaying
    ? {
        sourceId: 'youtube',
        sourceLabel: 'YouTube',
        title: youtubeNowPlaying.title,
        subtitle: null,
        artworkUrl: youtubeNowPlaying.thumbnailUrl,
        // Approximated as always "playing" once selected — this app has
        // no wiring for the YouTube IFrame Player API's real state
        // events, only the embed itself (see docs/features/
        // 028_Media_Controller.md's own "Architecture" section).
        isPlaying: true,
        embedUrl: `https://www.youtube.com/embed/${youtubeNowPlaying.videoId}?autoplay=1`,
      }
    : null

  const wasBackendActive = useRef(false)
  const wasYoutubeActive = useRef(false)
  const backendActivatedAt = useRef(0)
  const youtubeActivatedAt = useRef(0)

  const backendActiveNow = backendInfo !== null
  if (backendActiveNow && !wasBackendActive.current) backendActivatedAt.current = Date.now()
  wasBackendActive.current = backendActiveNow

  const youtubeActiveNow = youtubeInfo !== null
  if (youtubeActiveNow && !wasYoutubeActive.current) youtubeActivatedAt.current = Date.now()
  wasYoutubeActive.current = youtubeActiveNow

  let active: NowPlayingInfo | null
  if (backendInfo && youtubeInfo) {
    active = backendActivatedAt.current >= youtubeActivatedAt.current ? backendInfo : youtubeInfo
  } else {
    active = backendInfo ?? youtubeInfo
  }

  async function runBackendCommand(command: () => Promise<void>) {
    try {
      await command()
    } finally {
      refetch()
    }
  }

  const controls: MediaControls = {}
  if (active && active === backendInfo && backendData) {
    if (backendData.supports_play) controls.play = () => void runBackendCommand(playMedia)
    if (backendData.supports_pause) controls.pause = () => void runBackendCommand(pauseMedia)
    if (backendData.supports_next) controls.next = () => void runBackendCommand(nextMedia)
    if (backendData.supports_previous) {
      controls.previous = () => void runBackendCommand(previousMedia)
    }
  } else if (active && active === youtubeInfo) {
    controls.stop = () => setYoutubeNowPlaying(null)
  }

  let state: NowPlayingState
  if (youtubeInfo) {
    // YouTube's own state is always immediately known (no fetch to
    // wait on) — don't block showing it on Spotify's own status call.
    state = { kind: 'success', nowPlaying: active }
  } else if (backendState.kind === 'loading') {
    state = { kind: 'loading' }
  } else if (backendState.kind === 'error') {
    state = { kind: 'error' }
  } else {
    state = { kind: 'success', nowPlaying: active }
  }

  return { state, controls }
}
