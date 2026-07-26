import { useEffect, useState } from 'react'
import { ApiError } from './client'
import { fetchNewsHeadlines } from './news'
import type { NewsHeadlineResponse } from './news'

export type NewsState =
  | { kind: 'loading' }
  | { kind: 'success'; data: NewsHeadlineResponse[] }
  | { kind: 'unavailable' }
  | { kind: 'error' }

export interface UseNewsResult {
  newsState: NewsState
}

// No status pre-check, same reasoning as useCalendar.ts: there's no form
// to disable ahead of time here (the widget just lists headlines on
// load), so the fetch's own 503 ("not configured or the feed failed")
// already tells the widget everything it needs — see
// backend/app/api/v1/endpoints/news.py's get_news_headlines.
export function useNews(): UseNewsResult {
  const [newsState, setNewsState] = useState<NewsState>({ kind: 'loading' })

  useEffect(() => {
    let cancelled = false

    fetchNewsHeadlines()
      .then((data) => {
        if (!cancelled) setNewsState({ kind: 'success', data: data.headlines })
      })
      .catch((err: unknown) => {
        if (cancelled) return
        if (err instanceof ApiError && err.status === 503) {
          setNewsState({ kind: 'unavailable' })
        } else {
          setNewsState({ kind: 'error' })
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  return { newsState }
}
