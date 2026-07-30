import { useCallback } from 'react';
import { healthApi } from '../api/health';
import { useApiResource } from './useApiResource';

export function useHealth() {
  const fetcher = useCallback(() => healthApi.get(), []);
  return useApiResource(fetcher);
}
