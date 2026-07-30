import { apiClient } from './client';

export interface Reminder {
  id: number;
  title: string;
  description: string | null;
  remind_at: string;
  completed: boolean;
  fired_at: string | null;
  created_at: string;
  updated_at: string;
}

interface ReminderListResponse {
  reminders: Reminder[];
}

export interface ReminderCreateInput {
  title: string;
  description?: string | null;
  /** ISO 8601 with an explicit offset — see backend/app/api/v1/endpoints/reminders.py. */
  remind_at: string;
}

export interface ReminderUpdateInput {
  title?: string;
  description?: string | null;
  remind_at?: string;
  completed?: boolean;
}

export const remindersApi = {
  list: (): Promise<Reminder[]> =>
    apiClient.get<ReminderListResponse>('/reminders').then(r => r.reminders),
  create: (input: ReminderCreateInput): Promise<Reminder> =>
    apiClient.post<Reminder>('/reminders', input),
  update: (id: number, patch: ReminderUpdateInput): Promise<Reminder> =>
    apiClient.patch<Reminder>(`/reminders/${id}`, patch),
  remove: (id: number): Promise<void> => apiClient.delete(`/reminders/${id}`),
};
