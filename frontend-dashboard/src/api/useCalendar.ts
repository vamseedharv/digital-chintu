import { useEffect, useState } from 'react'
import { ApiError } from './client'
import { fetchCalendarEvents } from './calendar'
import type { CalendarEventResponse } from './calendar'

export type EventsState =
  | { kind: 'loading' }
  | { kind: 'success'; data: CalendarEventResponse[] }
  | { kind: 'unavailable' }
  | { kind: 'error' }

export interface UseCalendarResult {
  eventsState: EventsState
}

// No status pre-check the way useSearch.ts has one: there's no form to
// disable ahead of time here (the widget just lists upcoming events on
// load), so the events call's own 503 ("not configured or the feed
// failed") already tells the widget everything it needs — see
// backend/app/api/v1/endpoints/calendar.py's get_calendar_events.
export function useCalendar(): UseCalendarResult {
  const [eventsState, setEventsState] = useState<EventsState>({ kind: 'loading' })

  useEffect(() => {
    let cancelled = false

    fetchCalendarEvents()
      .then((data) => {
        if (!cancelled) setEventsState({ kind: 'success', data: data.events })
      })
      .catch((err: unknown) => {
        if (cancelled) return
        if (err instanceof ApiError && err.status === 503) {
          setEventsState({ kind: 'unavailable' })
        } else {
          setEventsState({ kind: 'error' })
        }
      })

    return () => {
      cancelled = true
    }
  }, [])

  return { eventsState }
}
