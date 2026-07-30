import { useCallback } from 'react';
import { Todo, TodoCreateInput, todosApi } from '../api/todos';
import { useApiResource } from './useApiResource';

export function useTodos() {
  const fetcher = useCallback(() => todosApi.list(), []);
  const { state, refetch } = useApiResource(fetcher);

  const create = useCallback(
    async (input: TodoCreateInput) => {
      await todosApi.create(input);
      await refetch();
    },
    [refetch],
  );

  const setCompleted = useCallback(
    async (id: number, completed: boolean) => {
      await todosApi.update(id, { completed });
      await refetch();
    },
    [refetch],
  );

  const remove = useCallback(
    async (id: number) => {
      await todosApi.remove(id);
      await refetch();
    },
    [refetch],
  );

  return { state, refetch, create, setCompleted, remove };
}

export type { Todo };
