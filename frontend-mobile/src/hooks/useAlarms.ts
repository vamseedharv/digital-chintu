import { useCallback } from 'react';
import { Alarm, AlarmCreateInput, alarmsApi } from '../api/alarms';
import { useApiResource } from './useApiResource';

export function useAlarms() {
  const fetcher = useCallback(() => alarmsApi.list(), []);
  const { state, refetch } = useApiResource(fetcher);

  const create = useCallback(
    async (input: AlarmCreateInput) => {
      await alarmsApi.create(input);
      await refetch();
    },
    [refetch],
  );

  const setEnabled = useCallback(
    async (id: number, enabled: boolean) => {
      await alarmsApi.update(id, { enabled });
      await refetch();
    },
    [refetch],
  );

  const remove = useCallback(
    async (id: number) => {
      await alarmsApi.remove(id);
      await refetch();
    },
    [refetch],
  );

  return { state, refetch, create, setEnabled, remove };
}

export type { Alarm };
