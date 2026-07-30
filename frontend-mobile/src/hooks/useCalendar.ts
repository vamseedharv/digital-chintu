import { useCallback } from 'react';
import { CalendarEvent, calendarApi } from '../api/calendar';
import { remindersApi } from '../api/reminders';
import { useApiResource } from './useApiResource';

interface CalendarData {
  available: boolean;
  events: CalendarEvent[];
}

export function useCalendar() {
  const fetcher = useCallback(async (): Promise<CalendarData> => {
    const status = await calendarApi.status();
    if (!status.available) {
      return { available: false, events: [] };
    }
    const events = await calendarApi.events();
    return { available: true, events };
  }, []);

  const { state, refetch } = useApiResource(fetcher);

  /** Reuses 017_Reminders' create endpoint directly — same shortcut the
   * dashboard's own CalendarWidget "Remind me" button uses. */
  const remindMe = useCallback((event: CalendarEvent) => {
    return remindersApi.create({ title: event.title, remind_at: event.start });
  }, []);

  return { state, refetch, remindMe };
}

export type { CalendarEvent };
