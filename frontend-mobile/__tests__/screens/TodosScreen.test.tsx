import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { todosApi } from '../../src/api/todos';
import { TodosScreen } from '../../src/screens/TodosScreen';

jest.mock('../../src/api/todos', () => ({
  todosApi: { list: jest.fn(), create: jest.fn(), update: jest.fn(), remove: jest.fn() },
}));

const mockedApi = todosApi as jest.Mocked<typeof todosApi>;

const baseTodo = {
  id: 1,
  title: 'Submit report',
  description: null,
  due_at: null,
  completed: false,
  created_at: '2026-07-01T00:00:00Z',
  updated_at: '2026-07-01T00:00:00Z',
};

describe('TodosScreen', () => {
  afterEach(() => jest.clearAllMocks());

  it('marks a past-due, incomplete todo as Overdue', async () => {
    mockedApi.list.mockResolvedValue([{ ...baseTodo, due_at: '2020-01-01T00:00:00Z' }]);
    render(<TodosScreen />);

    expect(await screen.findByText('Overdue')).toBeTruthy();
  });

  it('does not badge a completed todo even if its due date has passed', async () => {
    mockedApi.list.mockResolvedValue([
      { ...baseTodo, due_at: '2020-01-01T00:00:00Z', completed: true },
    ]);
    render(<TodosScreen />);

    await screen.findByText('Submit report');
    expect(screen.queryByText('Overdue')).toBeNull();
  });

  it('creates a todo without a due date', async () => {
    mockedApi.list.mockResolvedValue([]);
    mockedApi.create.mockResolvedValue(baseTodo);
    render(<TodosScreen />);
    await screen.findByText('No todos yet.');

    fireEvent.changeText(screen.getByPlaceholderText('Submit report'), 'Read a book');
    fireEvent.press(screen.getByTestId('add-todo'));

    await waitFor(() =>
      expect(mockedApi.create).toHaveBeenCalledWith({ title: 'Read a book', due_at: undefined }),
    );
  });

  it('completes and deletes a todo', async () => {
    mockedApi.list.mockResolvedValue([baseTodo]);
    mockedApi.update.mockResolvedValue({ ...baseTodo, completed: true });
    mockedApi.remove.mockResolvedValue(undefined);
    render(<TodosScreen />);
    await screen.findByText('Submit report');

    fireEvent.press(screen.getByLabelText('Mark Submit report as completed'));
    await waitFor(() => expect(mockedApi.update).toHaveBeenCalledWith(1, { completed: true }));

    fireEvent.press(screen.getByLabelText('Delete Submit report'));
    await waitFor(() => expect(mockedApi.remove).toHaveBeenCalledWith(1));
  });
});
