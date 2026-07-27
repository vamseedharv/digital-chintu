import { useCallback, useEffect, useState } from 'react'
import { ApiError } from './client'
import { fetchPlayback, fetchSpotifyStatus } from './spotify'
import type { PlaybackStateResponse, SpotifyStatusResponse } from './spotify'

export type SpotifyStatusState =
  | { kind: 'loading' }
  | { kind: 'success'; data: SpotifyStatusResponse }
  | { kind: 'error' }

// Used by the Settings page to decide which of "add credentials" /
// "connect your account" / "connected" to show — unlike
// WeatherApiKeyField, Spotify's OAuth handshake genuinely needs this
// (whether an authorize link even makes sense depends on whether
// credentials exist yet), so this is its own small status hook rather
// than reusing useSettings' draft-state flow.
export function useSpotifyStatus(): { statusState: SpotifyStatusState; refetch: () => void } {
  const [statusState, setStatusState] = useState<SpotifyStatusState>({ kind: 'loading' })
  const [refreshIndex, setRefreshIndex] = useState(0)

  useEffect(() => {
    let cancelled = false
    setStatusState({ kind: 'loading' })

    fetchSpotifyStatus()
      .then((data) => {
        if (!cancelled) setStatusState({ kind: 'success', data })
      })
      .catch(() => {
        if (!cancelled) setStatusState({ kind: 'error' })
      })

    return () => {
      cancelled = true
    }
  }, [refreshIndex])

  const refetch = useCallback(() => setRefreshIndex((n) => n + 1), [])
  return { statusState, refetch }
}

export type SpotifyPlaybackState =
  | { kind: 'loading' }
  | { kind: 'success'; data: PlaybackStateResponse | null }
  | { kind: 'unavailable' }
  | { kind: 'error' }

// `data: null` (inside the 'success' state) means "connected, but
// nothing is currently playing" — distinct from 'unavailable' (not
// configured/connected at all), same 503-vs-empty-result split
// useWeather.ts/useNews.ts already established for their own widgets.
// `refetch` lets the dashboard widget re-poll right after a play/pause/
// skip command, since this app doesn't otherwise poll on an interval
// (see useWeather.ts's own "fetch on mount only" precedent).
export function useSpotifyPlayback(): {
  playbackState: SpotifyPlaybackState
  refetch: () => void
} {
  const [playbackState, setPlaybackState] = useState<SpotifyPlaybackState>({ kind: 'loading' })
  const [refreshIndex, setRefreshIndex] = useState(0)

  useEffect(() => {
    let cancelled = false
    setPlaybackState({ kind: 'loading' })

    fetchPlayback()
      .then((data) => {
        if (!cancelled) setPlaybackState({ kind: 'success', data })
      })
      .catch((err: unknown) => {
        if (cancelled) return
        if (err instanceof ApiError && err.status === 503) {
          setPlaybackState({ kind: 'unavailable' })
        } else {
          setPlaybackState({ kind: 'error' })
        }
      })

    return () => {
      cancelled = true
    }
  }, [refreshIndex])

  const refetch = useCallback(() => setRefreshIndex((n) => n + 1), [])
  return { playbackState, refetch }
}
