import { useCallback, useEffect, useState } from 'react'
import { ApiError } from './client'
import { fetchYouTubeStatus, searchYouTube } from './youtube'
import type { YouTubeSearchResponse, YouTubeStatusResponse } from './youtube'

export type YouTubeStatusState =
  { kind: 'loading' } | { kind: 'success'; data: YouTubeStatusResponse } | { kind: 'error' }

export type YouTubeQueryState =
  | { kind: 'idle' }
  | { kind: 'searching' }
  | { kind: 'success'; data: YouTubeSearchResponse }
  | { kind: 'unavailable' }
  | { kind: 'error' }

export interface UseYouTubeResult {
  status: YouTubeStatusState
  queryState: YouTubeQueryState
  runSearch: (query: string) => Promise<void>
}

// Mirrors useSearch.ts's exact shape — a status pre-check (so the widget
// can hint "not configured" before a user even submits a query) plus a
// separate query state for the search action itself.
export function useYouTube(): UseYouTubeResult {
  const [status, setStatus] = useState<YouTubeStatusState>({ kind: 'loading' })
  const [queryState, setQueryState] = useState<YouTubeQueryState>({ kind: 'idle' })

  useEffect(() => {
    let cancelled = false

    fetchYouTubeStatus()
      .then((data) => {
        if (!cancelled) setStatus({ kind: 'success', data })
      })
      .catch(() => {
        if (!cancelled) setStatus({ kind: 'error' })
      })

    return () => {
      cancelled = true
    }
  }, [])

  const runSearch = useCallback(async (query: string) => {
    setQueryState({ kind: 'searching' })
    try {
      const data = await searchYouTube(query)
      setQueryState({ kind: 'success', data })
    } catch (err) {
      if (err instanceof ApiError && err.status === 503) {
        setQueryState({ kind: 'unavailable' })
      } else {
        setQueryState({ kind: 'error' })
      }
    }
  }, [])

  return { status, queryState, runSearch }
}
