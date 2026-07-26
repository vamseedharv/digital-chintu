import { apiGet } from './client'

export interface CalendarStatusResponse {
  available: boolean
}

export interface CalendarEventResponse {
  uid: string
  title: string
  start: string
  end: string | null
  all_day: boolean
  location: string | null
  description: string | null
}

export interface CalendarEventListResponse {
  events: CalendarEventResponse[]
}

export function fetchCalendarStatus(): Promise<CalendarStatusResponse> {
  return apiGet<CalendarStatusResponse>('/api/v1/calendar/status')
}

export function fetchCalendarEvents(): Promise<CalendarEventListResponse> {
  return apiGet<CalendarEventListResponse>('/api/v1/calendar/events')
}
