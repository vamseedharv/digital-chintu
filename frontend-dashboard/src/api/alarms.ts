import { apiDelete, apiGet, apiPatch, apiPost } from './client'

// Matches app/domain/alarms.py's `Weekday` — a string-valued weekday, not
// a number, since it round-trips directly as a JSON value.
export type Weekday =
  'monday' | 'tuesday' | 'wednesday' | 'thursday' | 'friday' | 'saturday' | 'sunday'

export const ALL_WEEKDAYS: Weekday[] = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
]

export interface AlarmResponse {
  id: number
  label: string
  time_of_day: string
  days_of_week: Weekday[]
  enabled: boolean
  last_fired_at: string | null
  created_at: string
  updated_at: string
}

export interface AlarmListResponse {
  alarms: AlarmResponse[]
}

export interface AlarmCreate {
  label: string
  time_of_day: string
  days_of_week: Weekday[]
  enabled?: boolean
}

export interface AlarmUpdate {
  label?: string
  time_of_day?: string
  days_of_week?: Weekday[]
  enabled?: boolean
}

export function fetchAlarms(): Promise<AlarmListResponse> {
  return apiGet<AlarmListResponse>('/api/v1/alarms')
}

export function createAlarm(body: AlarmCreate): Promise<AlarmResponse> {
  return apiPost<AlarmResponse>('/api/v1/alarms', body)
}

export function updateAlarm(id: number, body: AlarmUpdate): Promise<AlarmResponse> {
  return apiPatch<AlarmResponse>(`/api/v1/alarms/${id}`, body)
}

export function deleteAlarm(id: number): Promise<void> {
  return apiDelete(`/api/v1/alarms/${id}`)
}
