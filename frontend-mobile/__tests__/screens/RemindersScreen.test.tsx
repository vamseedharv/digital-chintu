import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { remindersApi } from '../../src/api/reminders';
import { RemindersScreen } from '../../src/screens/RemindersScreen';

jest.mock('../../src/api/reminders', () => ({
  remindersApi: { list: jest.fn(), create: jest.fn(), update: jest.fn(), remove: jest.fn() },
}));

const mockedApi = remindersApi as jest.Mocked<typeof remindersApi>;

const sampleReminder = {
  id: 1,
  title: 'Water plants',
  description: null,
  remind_at: '2026-08-01T10:00:00Z',
  completed: false,
  fired_at: null,
  created_at: '2026-07-01T00:00:00Z',
  updated_at: '2026-07-01T00:00:00Z',
};

describe('RemindersScreen', () => {
  afterEach(() => jest.clearAllMocks());

  it('lists reminders once loaded', async () => {
    mockedApi.list.mockResolvedValue([sampleReminder]);
    render(<RemindersScreen />);

    expect(await screen.findByText('Water plants')).toBeTruthy();
  });

  it('shows an empty state when there are no reminders', async () => {
    mockedApi.list.mockResolvedValue([]);
    render(<RemindersScreen />);

    expect(await screen.findByText('No reminders yet.')).toBeTruthy();
  });

  it('creates a reminder from the form and refetches the list', async () => {
    mockedApi.list.mockResolvedValue([]);
    mockedApi.create.mockResolvedValue(sampleReminder);
    render(<RemindersScreen />);
    await screen.findByText('No reminders yet.');

    fireEvent.changeText(screen.getByPlaceholderText('Water the plants'), 'Buy milk');
    fireEvent.changeText(
      screen.getByPlaceholderText('2026-08-01T10:00:00+05:30'),
      '2026-08-02T09:00:00+05:30',
    );
    fireEvent.press(screen.getByTestId('add-reminder'));

    await waitFor(() =>
      expect(mockedApi.create).toHaveBeenCalledWith({
        title: 'Buy milk',
        remind_at: '2026-08-02T09:00:00+05:30',
      }),
    );
    expect(mockedApi.list).toHaveBeenCalledTimes(2);
  });

  it('toggles completion via the checkbox', async () => {
    mockedApi.list.mockResolvedValue([sampleReminder]);
    mockedApi.update.mockResolvedValue({ ...sampleReminder, completed: true });
    render(<RemindersScreen />);
    await screen.findByText('Water plants');

    fireEvent.press(screen.getByLabelText('Mark Water plants as completed'));

    await waitFor(() => expect(mockedApi.update).toHaveBeenCalledWith(1, { completed: true }));
  });

  it('deletes a reminder', async () => {
    mockedApi.list.mockResolvedValue([sampleReminder]);
    mockedApi.remove.mockResolvedValue(undefined);
    render(<RemindersScreen />);
    await screen.findByText('Water plants');

    fireEvent.press(screen.getByLabelText('Delete Water plants'));

    await waitFor(() => expect(mockedApi.remove).toHaveBeenCalledWith(1));
  });
});
