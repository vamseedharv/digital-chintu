import { apiDelete, apiGet, apiPatch, apiPost } from './client'

export interface ReminderResponse {
  id: number
  title: string
  description: string | null
  remind_at: string
  completed: boolean
  fired_at: string | null
  created_at: string
  updated_at: string
}

export interface ReminderListResponse {
  reminders: ReminderResponse[]
}

export interface ReminderCreate {
  title: string
  description?: string | null
  remind_at: string
}

export interface ReminderUpdate {
  title?: string
  description?: string | null
  remind_at?: string
  completed?: boolean
}

export function fetchReminders(): Promise<ReminderListResponse> {
  return apiGet<ReminderListResponse>('/api/v1/reminders')
}

export function createReminder(body: ReminderCreate): Promise<ReminderResponse> {
  return apiPost<ReminderResponse>('/api/v1/reminders', body)
}

export function updateReminder(id: number, body: ReminderUpdate): Promise<ReminderResponse> {
  return apiPatch<ReminderResponse>(`/api/v1/reminders/${id}`, body)
}

export function deleteReminder(id: number): Promise<void> {
  return apiDelete(`/api/v1/reminders/${id}`)
}
