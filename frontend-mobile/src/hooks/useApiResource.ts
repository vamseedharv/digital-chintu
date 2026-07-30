import { useCallback, useEffect, useState } from 'react';
import { ApiError } from '../api/client';

export type ResourceState<T> =
  | { status: 'loading' }
  | { status: 'unreachable'; message: string }
  | { status: 'error'; message: string }
  | { status: 'ready'; data: T };

/**
 * Shared loading/data/error state machine every resource-specific hook
 * builds on. Distinguishes "server unreachable" (`ApiError.status === 0`,
 * offline-first: show a non-crashing degraded state) from a real error
 * response, the same fail-soft split this app's own backend features use
 * for optional dependencies.
 */
export function useApiResource<T>(fetcher: () => Promise<T>) {
  const [state, setState] = useState<ResourceState<T>>({ status: 'loading' });

  const load = useCallback(() => {
    setState(prev => (prev.status === 'ready' ? prev : { status: 'loading' }));
    return fetcher()
      .then(data => setState({ status: 'ready', data }))
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 0) {
          setState({ status: 'unreachable', message: err.message });
        } else if (err instanceof ApiError) {
          setState({ status: 'error', message: err.message });
        } else {
          setState({ status: 'error', message: 'Something went wrong' });
        }
      });
  }, [fetcher]);

  useEffect(() => {
    load();
  }, [load]);

  return { state, refetch: load };
}
