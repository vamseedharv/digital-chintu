import { apiClient } from './client';

export interface CalendarStatus {
  available: boolean;
}

export interface CalendarEvent {
  uid: string;
  title: string;
  start: string;
  end: string | null;
  all_day: boolean;
  location: string | null;
  description: string | null;
}

interface CalendarEventListResponse {
  events: CalendarEvent[];
}

export const calendarApi = {
  status: (): Promise<CalendarStatus> => apiClient.get<CalendarStatus>('/calendar/status'),
  events: (): Promise<CalendarEvent[]> =>
    apiClient.get<CalendarEventListResponse>('/calendar/events').then(r => r.events),
};
