import { apiClient } from './client';

export type Weekday =
  | 'monday'
  | 'tuesday'
  | 'wednesday'
  | 'thursday'
  | 'friday'
  | 'saturday'
  | 'sunday';

export const ALL_WEEKDAYS: Weekday[] = [
  'monday',
  'tuesday',
  'wednesday',
  'thursday',
  'friday',
  'saturday',
  'sunday',
];

export interface Alarm {
  id: number;
  label: string;
  /** Bare local wall-clock time, "HH:MM:SS" — no timezone, matches the backend's `time` type. */
  time_of_day: string;
  days_of_week: Weekday[];
  enabled: boolean;
  last_fired_at: string | null;
  created_at: string;
  updated_at: string;
}

interface AlarmListResponse {
  alarms: Alarm[];
}

export interface AlarmCreateInput {
  label: string;
  time_of_day: string;
  days_of_week: Weekday[];
  enabled?: boolean;
}

export interface AlarmUpdateInput {
  label?: string;
  time_of_day?: string;
  days_of_week?: Weekday[];
  enabled?: boolean;
}

export const alarmsApi = {
  list: (): Promise<Alarm[]> => apiClient.get<AlarmListResponse>('/alarms').then(r => r.alarms),
  create: (input: AlarmCreateInput): Promise<Alarm> => apiClient.post<Alarm>('/alarms', input),
  update: (id: number, patch: AlarmUpdateInput): Promise<Alarm> =>
    apiClient.patch<Alarm>(`/alarms/${id}`, patch),
  remove: (id: number): Promise<void> => apiClient.delete(`/alarms/${id}`),
};
