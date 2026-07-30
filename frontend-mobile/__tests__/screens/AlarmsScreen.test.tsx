import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { Alarm, alarmsApi } from '../../src/api/alarms';
import { AlarmsScreen } from '../../src/screens/AlarmsScreen';

jest.mock('../../src/api/alarms', () => {
  const actual = jest.requireActual('../../src/api/alarms');
  return {
    ...actual,
    alarmsApi: { list: jest.fn(), create: jest.fn(), update: jest.fn(), remove: jest.fn() },
  };
});

const mockedApi = alarmsApi as jest.Mocked<typeof alarmsApi>;

const sampleAlarm: Alarm = {
  id: 1,
  label: 'Wake up',
  time_of_day: '07:00:00',
  days_of_week: ['monday', 'tuesday'],
  enabled: true,
  last_fired_at: null,
  created_at: '2026-07-01T00:00:00Z',
  updated_at: '2026-07-01T00:00:00Z',
};

describe('AlarmsScreen', () => {
  afterEach(() => jest.clearAllMocks());

  it('lists alarms with their time and weekdays', async () => {
    mockedApi.list.mockResolvedValue([sampleAlarm]);
    render(<AlarmsScreen />);

    expect(await screen.findByText('Wake up')).toBeTruthy();
    expect(screen.getByText('07:00 · Mon, Tue')).toBeTruthy();
  });

  it('creates an alarm with the selected weekdays', async () => {
    mockedApi.list.mockResolvedValue([]);
    mockedApi.create.mockResolvedValue(sampleAlarm);
    render(<AlarmsScreen />);
    await screen.findByText('No alarms yet.');

    fireEvent.changeText(screen.getByPlaceholderText('Wake up'), 'Gym time');
    fireEvent.changeText(screen.getByPlaceholderText('07:00'), '06:30');
    fireEvent.press(screen.getByLabelText('Toggle monday'));
    fireEvent.press(screen.getByLabelText('Toggle wednesday'));
    fireEvent.press(screen.getByTestId('add-alarm'));

    await waitFor(() =>
      expect(mockedApi.create).toHaveBeenCalledWith({
        label: 'Gym time',
        time_of_day: '06:30',
        days_of_week: ['monday', 'wednesday'],
      }),
    );
  });

  it('toggles enabled via the switch', async () => {
    mockedApi.list.mockResolvedValue([sampleAlarm]);
    mockedApi.update.mockResolvedValue({ ...sampleAlarm, enabled: false });
    render(<AlarmsScreen />);
    await screen.findByText('Wake up');

    fireEvent(screen.getByLabelText('Wake up enabled'), 'valueChange', false);

    await waitFor(() => expect(mockedApi.update).toHaveBeenCalledWith(1, { enabled: false }));
  });

  it('deletes an alarm', async () => {
    mockedApi.list.mockResolvedValue([sampleAlarm]);
    mockedApi.remove.mockResolvedValue(undefined);
    render(<AlarmsScreen />);
    await screen.findByText('Wake up');

    fireEvent.press(screen.getByLabelText('Delete Wake up'));

    await waitFor(() => expect(mockedApi.remove).toHaveBeenCalledWith(1));
  });
});
