import { useCallback, useEffect, useState } from 'react'
import { ApiError } from './client'
import { fetchSearchStatus, runSearch as runSearchApi } from './search'
import type { SearchResponse, SearchStatusResponse } from './search'

export type StatusState =
  { kind: 'loading' } | { kind: 'success'; data: SearchStatusResponse } | { kind: 'error' }

export type QueryState =
  | { kind: 'idle' }
  | { kind: 'searching' }
  | { kind: 'success'; data: SearchResponse }
  | { kind: 'unavailable' }
  | { kind: 'error' }

export interface UseSearchResult {
  status: StatusState
  queryState: QueryState
  runSearch: (query: string) => Promise<void>
}

export function useSearch(): UseSearchResult {
  const [status, setStatus] = useState<StatusState>({ kind: 'loading' })
  const [queryState, setQueryState] = useState<QueryState>({ kind: 'idle' })

  useEffect(() => {
    let cancelled = false

    fetchSearchStatus()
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
      const data = await runSearchApi(query)
      setQueryState({ kind: 'success', data })
    } catch (err) {
      // The backend returns 503 specifically when search isn't configured
      // or the provider failed (see backend/app/api/v1/endpoints/search.py)
      // — surfaced as its own state so the widget can show a friendlier
      // message than a generic error.
      if (err instanceof ApiError && err.status === 503) {
        setQueryState({ kind: 'unavailable' })
      } else {
        setQueryState({ kind: 'error' })
      }
    }
  }, [])

  return { status, queryState, runSearch }
}
