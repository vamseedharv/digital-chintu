import { ApiError, apiClient } from '../../src/api/client';
import { API_BASE_URL } from '../../src/config';

describe('apiClient', () => {
  const originalFetch = globalThis.fetch;

  afterEach(() => {
    globalThis.fetch = originalFetch;
    jest.resetAllMocks();
  });

  it('GETs from the configured base URL and returns the parsed JSON body', async () => {
    globalThis.fetch = jest.fn().mockResolvedValue({
      ok: true,
      status: 200,
      json: async () => ({ hello: 'world' }),
    }) as unknown as typeof fetch;

    const result = await apiClient.get<{ hello: string }>('/health');

    expect(globalThis.fetch).toHaveBeenCalledWith(
      `${API_BASE_URL}/health`,
      expect.objectContaining({ headers: expect.objectContaining({ 'Content-Type': 'application/json' }) }),
    );
    expect(result).toEqual({ hello: 'world' });
  });

  it('POSTs a JSON-serialized body', async () => {
    globalThis.fetch = jest.fn().mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({ id: 1 }),
    }) as unknown as typeof fetch;

    await apiClient.post('/reminders', { title: 'Water plants' });

    expect(globalThis.fetch).toHaveBeenCalledWith(
      `${API_BASE_URL}/reminders`,
      expect.objectContaining({ method: 'POST', body: JSON.stringify({ title: 'Water plants' }) }),
    );
  });

  it('returns undefined for a 204 No Content response without parsing a body', async () => {
    const json = jest.fn();
    globalThis.fetch = jest.fn().mockResolvedValue({ ok: true, status: 204, json }) as unknown as typeof fetch;

    const result = await apiClient.delete('/reminders/1');

    expect(result).toBeUndefined();
    expect(json).not.toHaveBeenCalled();
  });

  it('throws an ApiError with the response detail on a non-OK response', async () => {
    globalThis.fetch = jest.fn().mockResolvedValue({
      ok: false,
      status: 422,
      statusText: 'Unprocessable Entity',
      json: async () => ({ detail: 'title must not be blank' }),
    }) as unknown as typeof fetch;

    await expect(apiClient.get('/reminders')).rejects.toMatchObject({
      status: 422,
      message: 'title must not be blank',
    });
  });

  it('falls back to statusText when the error body has no detail field', async () => {
    globalThis.fetch = jest.fn().mockResolvedValue({
      ok: false,
      status: 500,
      statusText: 'Internal Server Error',
      json: async () => ({}),
    }) as unknown as typeof fetch;

    await expect(apiClient.get('/reminders')).rejects.toMatchObject({
      status: 500,
      message: 'Internal Server Error',
    });
  });

  it('throws an ApiError with status 0 when the network request itself fails', async () => {
    globalThis.fetch = jest.fn().mockRejectedValue(new TypeError('Network request failed'));

    await expect(apiClient.get('/health')).rejects.toBeInstanceOf(ApiError);
    await expect(apiClient.get('/health')).rejects.toMatchObject({ status: 0 });
  });
});
