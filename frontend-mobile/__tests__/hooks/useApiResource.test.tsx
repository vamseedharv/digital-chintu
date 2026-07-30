import { act, renderHook, waitFor } from '@testing-library/react-native';
import { ApiError } from '../../src/api/client';
import { useApiResource } from '../../src/hooks/useApiResource';

describe('useApiResource', () => {
  it('starts loading, then resolves to ready with the fetched data', async () => {
    const fetcher = jest.fn().mockResolvedValue({ hello: 'world' });
    const { result } = renderHook(() => useApiResource(fetcher));

    expect(result.current.state).toEqual({ status: 'loading' });

    await waitFor(() => {
      expect(result.current.state).toEqual({ status: 'ready', data: { hello: 'world' } });
    });
  });

  it('surfaces a network failure (ApiError status 0) as "unreachable"', async () => {
    const fetcher = jest.fn().mockRejectedValue(new ApiError(0, 'Could not reach the Digital Chintu server'));
    const { result } = renderHook(() => useApiResource(fetcher));

    await waitFor(() => {
      expect(result.current.state.status).toBe('unreachable');
    });
  });

  it('surfaces a real HTTP error as "error", distinct from "unreachable"', async () => {
    const fetcher = jest.fn().mockRejectedValue(new ApiError(500, 'Internal Server Error'));
    const { result } = renderHook(() => useApiResource(fetcher));

    await waitFor(() => {
      expect(result.current.state).toEqual({ status: 'error', message: 'Internal Server Error' });
    });
  });

  it('refetch() re-invokes the fetcher and can recover from an error to ready', async () => {
    const fetcher = jest.fn().mockRejectedValueOnce(new ApiError(500, 'boom')).mockResolvedValueOnce({ ok: true });
    const { result } = renderHook(() => useApiResource(fetcher));

    await waitFor(() => expect(result.current.state.status).toBe('error'));

    await act(async () => {
      await result.current.refetch();
    });

    expect(result.current.state).toEqual({ status: 'ready', data: { ok: true } });
    expect(fetcher).toHaveBeenCalledTimes(2);
  });
});
