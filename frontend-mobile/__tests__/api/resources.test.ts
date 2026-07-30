import { alarmsApi } from '../../src/api/alarms';
import { calendarApi } from '../../src/api/calendar';
import { apiClient } from '../../src/api/client';
import { notesApi } from '../../src/api/notes';
import { remindersApi } from '../../src/api/reminders';
import { shoppingListApi } from '../../src/api/shopping';
import { todosApi } from '../../src/api/todos';

jest.mock('../../src/api/client', () => ({
  apiClient: {
    get: jest.fn(),
    post: jest.fn(),
    patch: jest.fn(),
    delete: jest.fn(),
  },
}));

const mockedClient = apiClient as jest.Mocked<typeof apiClient>;

describe('resource api modules', () => {
  afterEach(() => {
    jest.clearAllMocks();
  });

  it('remindersApi.list unwraps the {reminders: []} envelope', async () => {
    mockedClient.get.mockResolvedValue({ reminders: [{ id: 1 }] });
    const result = await remindersApi.list();
    expect(mockedClient.get).toHaveBeenCalledWith('/reminders');
    expect(result).toEqual([{ id: 1 }]);
  });

  it('remindersApi.create sends snake_case fields as-is', async () => {
    mockedClient.post.mockResolvedValue({ id: 1 });
    await remindersApi.create({ title: 'Water plants', remind_at: '2026-08-01T10:00:00+05:30' });
    expect(mockedClient.post).toHaveBeenCalledWith('/reminders', {
      title: 'Water plants',
      remind_at: '2026-08-01T10:00:00+05:30',
    });
  });

  it('remindersApi.update PATCHes only the given fields', async () => {
    mockedClient.patch.mockResolvedValue({ id: 1 });
    await remindersApi.update(1, { completed: true });
    expect(mockedClient.patch).toHaveBeenCalledWith('/reminders/1', { completed: true });
  });

  it('alarmsApi.list unwraps the {alarms: []} envelope', async () => {
    mockedClient.get.mockResolvedValue({ alarms: [] });
    const result = await alarmsApi.list();
    expect(mockedClient.get).toHaveBeenCalledWith('/alarms');
    expect(result).toEqual([]);
  });

  it('todosApi.update can explicitly clear due_at with null', async () => {
    mockedClient.patch.mockResolvedValue({ id: 1 });
    await todosApi.update(1, { due_at: null });
    expect(mockedClient.patch).toHaveBeenCalledWith('/todos/1', { due_at: null });
  });

  it('shoppingListApi.list unwraps the {items: []} envelope', async () => {
    mockedClient.get.mockResolvedValue({ items: [{ id: 2, name: 'Milk' }] });
    const result = await shoppingListApi.list();
    expect(mockedClient.get).toHaveBeenCalledWith('/shopping-list');
    expect(result).toEqual([{ id: 2, name: 'Milk' }]);
  });

  it('notesApi.list omits the query string when no search term is given', async () => {
    mockedClient.get.mockResolvedValue({ notes: [] });
    await notesApi.list();
    expect(mockedClient.get).toHaveBeenCalledWith('/notes');
  });

  it('notesApi.list URL-encodes a search term as ?q=', async () => {
    mockedClient.get.mockResolvedValue({ notes: [] });
    await notesApi.list('milk & eggs');
    expect(mockedClient.get).toHaveBeenCalledWith('/notes?q=milk%20%26%20eggs');
  });

  it('calendarApi.status/events call the read-only endpoints', async () => {
    mockedClient.get.mockResolvedValueOnce({ available: true });
    await calendarApi.status();
    expect(mockedClient.get).toHaveBeenCalledWith('/calendar/status');

    mockedClient.get.mockResolvedValueOnce({ events: [] });
    await calendarApi.events();
    expect(mockedClient.get).toHaveBeenCalledWith('/calendar/events');
  });

  it('every remove() call issues a DELETE against the item-scoped path', async () => {
    mockedClient.delete.mockResolvedValue(undefined);
    await remindersApi.remove(5);
    await todosApi.remove(6);
    await shoppingListApi.remove(7);
    await notesApi.remove(8);
    expect(mockedClient.delete).toHaveBeenNthCalledWith(1, '/reminders/5');
    expect(mockedClient.delete).toHaveBeenNthCalledWith(2, '/todos/6');
    expect(mockedClient.delete).toHaveBeenNthCalledWith(3, '/shopping-list/7');
    expect(mockedClient.delete).toHaveBeenNthCalledWith(4, '/notes/8');
  });
});
