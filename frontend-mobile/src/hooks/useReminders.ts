import { useCallback } from 'react';
import { Reminder, ReminderCreateInput, remindersApi } from '../api/reminders';
import { useApiResource } from './useApiResource';

export function useReminders() {
  const fetcher = useCallback(() => remindersApi.list(), []);
  const { state, refetch } = useApiResource(fetcher);

  const create = useCallback(
    async (input: ReminderCreateInput) => {
      await remindersApi.create(input);
      await refetch();
    },
    [refetch],
  );

  const setCompleted = useCallback(
    async (id: number, completed: boolean) => {
      await remindersApi.update(id, { completed });
      await refetch();
    },
    [refetch],
  );

  const remove = useCallback(
    async (id: number) => {
      await remindersApi.remove(id);
      await refetch();
    },
    [refetch],
  );

  return { state, refetch, create, setCompleted, remove };
}

export type { Reminder };
