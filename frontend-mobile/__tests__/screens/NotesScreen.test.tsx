import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { notesApi } from '../../src/api/notes';
import { NotesScreen } from '../../src/screens/NotesScreen';

jest.mock('../../src/api/notes', () => ({
  notesApi: { list: jest.fn(), create: jest.fn(), update: jest.fn(), remove: jest.fn() },
}));

const mockedApi = notesApi as jest.Mocked<typeof notesApi>;

describe('NotesScreen', () => {
  afterEach(() => jest.clearAllMocks());

  it('shows notes once loaded, falling back to a body excerpt when untitled', async () => {
    mockedApi.list.mockResolvedValue([
      { id: 1, title: null, body: 'Buy groceries for the week', created_at: '', updated_at: '' },
    ]);
    render(<NotesScreen />);

    expect(await screen.findByText('Buy groceries for the week')).toBeTruthy();
  });

  it('re-fetches with the search query as the user types', async () => {
    mockedApi.list.mockResolvedValue([]);
    render(<NotesScreen />);
    await screen.findByText('No notes yet.');

    fireEvent.changeText(screen.getByTestId('notes-search'), 'grocery');

    await waitFor(() => expect(mockedApi.list).toHaveBeenLastCalledWith('grocery'));
  });

  it('creates a note with a title and body', async () => {
    mockedApi.list.mockResolvedValue([]);
    mockedApi.create.mockResolvedValue({
      id: 1,
      title: 'Groceries',
      body: 'Milk, eggs',
      created_at: '',
      updated_at: '',
    });
    render(<NotesScreen />);
    await screen.findByText('No notes yet.');

    fireEvent.changeText(screen.getByPlaceholderText('Groceries'), 'Groceries');
    fireEvent.changeText(screen.getByPlaceholderText('Write a note...'), 'Milk, eggs');
    fireEvent.press(screen.getByTestId('add-note'));

    await waitFor(() =>
      expect(mockedApi.create).toHaveBeenCalledWith({ title: 'Groceries', body: 'Milk, eggs' }),
    );
  });

  it('deletes a note', async () => {
    mockedApi.list.mockResolvedValue([
      { id: 1, title: 'Groceries', body: 'Milk, eggs', created_at: '', updated_at: '' },
    ]);
    mockedApi.remove.mockResolvedValue(undefined);
    render(<NotesScreen />);
    await screen.findByText('Groceries');

    fireEvent.press(screen.getByLabelText('Delete Groceries'));

    await waitFor(() => expect(mockedApi.remove).toHaveBeenCalledWith(1));
  });
});
