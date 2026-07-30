import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { healthApi } from '../../src/api/health';
import { RootNavigator } from '../../src/navigation/RootNavigator';

jest.mock('../../src/api/health', () => ({ healthApi: { get: jest.fn() } }));
jest.mock('../../src/api/reminders', () => ({ remindersApi: { list: jest.fn().mockResolvedValue([]) } }));
jest.mock('../../src/api/alarms', () => {
  const actual = jest.requireActual('../../src/api/alarms');
  return { ...actual, alarmsApi: { list: jest.fn().mockResolvedValue([]) } };
});
jest.mock('../../src/api/todos', () => ({ todosApi: { list: jest.fn().mockResolvedValue([]) } }));
jest.mock('../../src/api/shopping', () => ({ shoppingListApi: { list: jest.fn().mockResolvedValue([]) } }));
jest.mock('../../src/api/notes', () => ({ notesApi: { list: jest.fn().mockResolvedValue([]) } }));
jest.mock('../../src/api/calendar', () => ({
  calendarApi: { status: jest.fn().mockResolvedValue({ available: false }), events: jest.fn() },
}));

const mockedHealthApi = healthApi as jest.Mocked<typeof healthApi>;

describe('HomeScreen (via RootNavigator)', () => {
  it('greets with the app name and shows server status once loaded', async () => {
    mockedHealthApi.get.mockResolvedValue({ status: 'ok', app_name: 'Ramu', environment: 'development' });

    render(<RootNavigator />);

    expect(await screen.findByText("Hello, I'm Ramu")).toBeTruthy();
    expect(await screen.findByTestId('health-status')).toBeTruthy();
  });

  it('shows a retryable error state when the backend is unreachable', async () => {
    const { ApiError } = jest.requireActual('../../src/api/client');
    mockedHealthApi.get.mockRejectedValue(new ApiError(0, 'Could not reach the Digital Chintu server'));

    render(<RootNavigator />);

    expect(await screen.findByTestId('health-error-view')).toBeTruthy();
    expect(screen.getByText('Could not reach the Digital Chintu server')).toBeTruthy();
  });

  it('navigates to the Reminders screen when its tile is pressed', async () => {
    mockedHealthApi.get.mockResolvedValue({ status: 'ok', app_name: 'Ramu', environment: 'development' });

    render(<RootNavigator />);
    await waitFor(() => expect(screen.getByText('Reminders')).toBeTruthy());

    fireEvent.press(screen.getByText('Reminders'));

    await waitFor(() => expect(screen.getByTestId('add-reminder')).toBeTruthy());
  });
});
