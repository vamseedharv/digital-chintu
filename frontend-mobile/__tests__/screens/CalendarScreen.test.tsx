import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { calendarApi } from '../../src/api/calendar';
import { remindersApi } from '../../src/api/reminders';
import { CalendarScreen } from '../../src/screens/CalendarScreen';

jest.mock('../../src/api/calendar', () => ({
  calendarApi: { status: jest.fn(), events: jest.fn() },
}));
jest.mock('../../src/api/reminders', () => ({
  remindersApi: { create: jest.fn() },
}));

const mockedCalendarApi = calendarApi as jest.Mocked<typeof calendarApi>;
const mockedRemindersApi = remindersApi as jest.Mocked<typeof remindersApi>;

describe('CalendarScreen', () => {
  afterEach(() => jest.clearAllMocks());

  it('shows a not-configured message when the feed is unavailable, without fetching events', async () => {
    mockedCalendarApi.status.mockResolvedValue({ available: false });
    render(<CalendarScreen />);

    expect(
      await screen.findByText('Google Calendar is not configured. Set a calendar feed URL in Settings.'),
    ).toBeTruthy();
    expect(mockedCalendarApi.events).not.toHaveBeenCalled();
  });

  it('lists upcoming events when the feed is available', async () => {
    mockedCalendarApi.status.mockResolvedValue({ available: true });
    mockedCalendarApi.events.mockResolvedValue([
      {
        uid: 'evt-1',
        title: 'Dentist appointment',
        start: '2026-08-05T09:00:00Z',
        end: null,
        all_day: false,
        location: 'Clinic',
        description: null,
      },
    ]);
    render(<CalendarScreen />);

    expect(await screen.findByText('Dentist appointment')).toBeTruthy();
  });

  it('"Remind me" creates a reminder from the event via the existing reminders endpoint', async () => {
    mockedCalendarApi.status.mockResolvedValue({ available: true });
    mockedCalendarApi.events.mockResolvedValue([
      {
        uid: 'evt-1',
        title: 'Dentist appointment',
        start: '2026-08-05T09:00:00Z',
        end: null,
        all_day: false,
        location: null,
        description: null,
      },
    ]);
    mockedRemindersApi.create.mockResolvedValue({} as never);
    render(<CalendarScreen />);
    await screen.findByText('Dentist appointment');

    fireEvent.press(screen.getByText('Remind me'));

    await waitFor(() =>
      expect(mockedRemindersApi.create).toHaveBeenCalledWith({
        title: 'Dentist appointment',
        remind_at: '2026-08-05T09:00:00Z',
      }),
    );
  });
});
