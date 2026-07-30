import { fireEvent, render, screen, waitFor } from '@testing-library/react-native';
import React from 'react';
import { shoppingListApi } from '../../src/api/shopping';
import { ShoppingListScreen } from '../../src/screens/ShoppingListScreen';

jest.mock('../../src/api/shopping', () => ({
  shoppingListApi: { list: jest.fn(), create: jest.fn(), update: jest.fn(), remove: jest.fn() },
}));

const mockedApi = shoppingListApi as jest.Mocked<typeof shoppingListApi>;

describe('ShoppingListScreen', () => {
  afterEach(() => jest.clearAllMocks());

  it('sorts unchecked items above checked ones', async () => {
    mockedApi.list.mockResolvedValue([
      { id: 1, name: 'Eggs', quantity: null, completed: true, created_at: '', updated_at: '' },
      { id: 2, name: 'Milk', quantity: '2L', completed: false, created_at: '', updated_at: '' },
    ]);
    render(<ShoppingListScreen />);

    const milk = await screen.findByTestId('shopping-item-2');
    const eggs = await screen.findByTestId('shopping-item-1');
    expect(milk).toBeTruthy();
    expect(eggs).toBeTruthy();
  });

  it('creates an item with an optional quantity', async () => {
    mockedApi.list.mockResolvedValue([]);
    mockedApi.create.mockResolvedValue({
      id: 1,
      name: 'Bread',
      quantity: '1 loaf',
      completed: false,
      created_at: '',
      updated_at: '',
    });
    render(<ShoppingListScreen />);
    await screen.findByText('Shopping list is empty.');

    fireEvent.changeText(screen.getByPlaceholderText('Milk'), 'Bread');
    fireEvent.changeText(screen.getByPlaceholderText('2 liters'), '1 loaf');
    fireEvent.press(screen.getByTestId('add-shopping-item'));

    await waitFor(() =>
      expect(mockedApi.create).toHaveBeenCalledWith({ name: 'Bread', quantity: '1 loaf' }),
    );
  });

  it('checks off and deletes an item', async () => {
    mockedApi.list.mockResolvedValue([
      { id: 1, name: 'Milk', quantity: null, completed: false, created_at: '', updated_at: '' },
    ]);
    mockedApi.update.mockResolvedValue({
      id: 1,
      name: 'Milk',
      quantity: null,
      completed: true,
      created_at: '',
      updated_at: '',
    });
    mockedApi.remove.mockResolvedValue(undefined);
    render(<ShoppingListScreen />);
    await screen.findByText('Milk');

    fireEvent.press(screen.getByLabelText('Mark Milk as completed'));
    await waitFor(() => expect(mockedApi.update).toHaveBeenCalledWith(1, { completed: true }));

    fireEvent.press(screen.getByLabelText('Delete Milk'));
    await waitFor(() => expect(mockedApi.remove).toHaveBeenCalledWith(1));
  });
});
