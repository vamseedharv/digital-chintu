import { useCallback } from 'react';
import { ShoppingItem, ShoppingItemCreateInput, shoppingListApi } from '../api/shopping';
import { useApiResource } from './useApiResource';

export function useShoppingList() {
  const fetcher = useCallback(() => shoppingListApi.list(), []);
  const { state, refetch } = useApiResource(fetcher);

  const create = useCallback(
    async (input: ShoppingItemCreateInput) => {
      await shoppingListApi.create(input);
      await refetch();
    },
    [refetch],
  );

  const setCompleted = useCallback(
    async (id: number, completed: boolean) => {
      await shoppingListApi.update(id, { completed });
      await refetch();
    },
    [refetch],
  );

  const remove = useCallback(
    async (id: number) => {
      await shoppingListApi.remove(id);
      await refetch();
    },
    [refetch],
  );

  return { state, refetch, create, setCompleted, remove };
}

export type { ShoppingItem };
