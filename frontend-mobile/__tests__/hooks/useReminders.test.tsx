import { act, renderHook, waitFor } from '@testing-library/react-native';
import { remindersApi } from '../../src/api/reminders';
import { useReminders } from '../../src/hooks/useReminders';

jest.mock('../../src/api/reminders', () => ({
  remindersApi: {
    list: jest.fn(),
    create: jest.fn(),
    update: jest.fn(),
    remove: jest.fn(),
  },
}));

const mockedApi = remindersApi as jest.Mocked<typeof remindersApi>;

describe('useReminders', () => {
  beforeEach(() => {
    mockedApi.list.mockResolvedValue([]);
  });

  afterEach(() => {
    jest.clearAllMocks();
  });

  it('loads the reminder list on mount', async () => {
    mockedApi.list.mockResolvedValue([
      {
        id: 1,
        title: 'Water plants',
        description: null,
        remind_at: '2026-08-01T10:00:00Z',
        completed: false,
        fired_at: null,
        created_at: '2026-07-01T00:00:00Z',
        updated_at: '2026-07-01T00:00:00Z',
      },
    ]);

    const { result } = renderHook(() => useReminders());

    await waitFor(() => expect(result.current.state.status).toBe('ready'));
    expect(result.current.state).toMatchObject({ status: 'ready', data: [{ title: 'Water plants' }] });
  });

  it('create() calls the API then refetches the list', async () => {
    const { result } = renderHook(() => useReminders());
    await waitFor(() => expect(result.current.state.status).toBe('ready'));

    mockedApi.create.mockResolvedValue({} as never);
    await act(async () => {
      await result.current.create({ title: 'New', remind_at: '2026-08-01T10:00:00Z' });
    });

    expect(mockedApi.create).toHaveBeenCalledWith({ title: 'New', remind_at: '2026-08-01T10:00:00Z' });
    expect(mockedApi.list).toHaveBeenCalledTimes(2);
  });

  it('setCompleted() patches the completed flag then refetches', async () => {
    const { result } = renderHook(() => useReminders());
    await waitFor(() => expect(result.current.state.status).toBe('ready'));

    mockedApi.update.mockResolvedValue({} as never);
    await act(async () => {
      await result.current.setCompleted(1, true);
    });

    expect(mockedApi.update).toHaveBeenCalledWith(1, { completed: true });
    expect(mockedApi.list).toHaveBeenCalledTimes(2);
  });

  it('remove() deletes then refetches', async () => {
    const { result } = renderHook(() => useReminders());
    await waitFor(() => expect(result.current.state.status).toBe('ready'));

    mockedApi.remove.mockResolvedValue(undefined);
    await act(async () => {
      await result.current.remove(1);
    });

    expect(mockedApi.remove).toHaveBeenCalledWith(1);
    expect(mockedApi.list).toHaveBeenCalledTimes(2);
  });
});
