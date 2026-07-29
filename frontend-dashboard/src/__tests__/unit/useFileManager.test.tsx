import { act, renderHook, waitFor } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useFileManager } from '../../api/useFileManager'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 500) {
  return { ok, status, json: async () => data }
}

const STATUS_AVAILABLE = { available: true, max_upload_bytes: 1024 }
const STATUS_UNAVAILABLE = { available: false, max_upload_bytes: 1024 }

describe('useFileManager', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('loads status and the root directory listing on mount', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(
        jsonResponse({
          path: '',
          entries: [
            {
              path: 'a.txt',
              name: 'a.txt',
              is_directory: false,
              size_bytes: 5,
              modified_at: '2026-01-01T00:00:00Z',
            },
          ],
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useFileManager())

    await waitFor(() => {
      expect(result.current.status).toEqual({ kind: 'success', data: STATUS_AVAILABLE })
    })
    await waitFor(() => {
      expect(result.current.listState.kind).toBe('success')
    })
    expect(result.current.listState.kind === 'success' && result.current.listState.data).toEqual([
      {
        path: 'a.txt',
        name: 'a.txt',
        is_directory: false,
        size_bytes: 5,
        modified_at: '2026-01-01T00:00:00Z',
      },
    ])
  })

  it('marks the listing unavailable when the backend returns 503', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_UNAVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ detail: 'not configured' }, false, 503))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useFileManager())

    await waitFor(() => {
      expect(result.current.listState).toEqual({ kind: 'unavailable' })
    })
  })

  it('re-fetches the new directory when navigateTo is called', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ path: '', entries: [] }))
      .mockResolvedValueOnce(jsonResponse({ path: 'sub', entries: [] }))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useFileManager())

    await waitFor(() => expect(result.current.listState.kind).toBe('success'))

    act(() => {
      result.current.navigateTo('sub')
    })

    await waitFor(() => {
      expect(result.current.directory).toBe('sub')
    })
    await waitFor(() => {
      expect(fetchMock).toHaveBeenCalledWith(expect.stringContaining('/api/v1/files?path=sub'))
    })
  })

  it('reloads the directory listing after a successful upload', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ path: '', entries: [] }))
      .mockResolvedValueOnce(
        jsonResponse({
          path: 'new.txt',
          name: 'new.txt',
          is_directory: false,
          size_bytes: 3,
          modified_at: '2026-01-01T00:00:00Z',
        }),
      )
      .mockResolvedValueOnce(
        jsonResponse({
          path: '',
          entries: [
            {
              path: 'new.txt',
              name: 'new.txt',
              is_directory: false,
              size_bytes: 3,
              modified_at: '2026-01-01T00:00:00Z',
            },
          ],
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useFileManager())
    await waitFor(() => expect(result.current.listState.kind).toBe('success'))

    const file = new File(['abc'], 'new.txt', { type: 'text/plain' })
    await act(async () => {
      await result.current.upload(file)
    })

    await waitFor(() => {
      expect(
        result.current.listState.kind === 'success' && result.current.listState.data,
      ).toHaveLength(1)
    })
    expect(result.current.uploading).toBe(false)
    expect(result.current.uploadError).toBe(false)
  })

  it('sets uploadError when the upload fails', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(jsonResponse({ path: '', entries: [] }))
      .mockResolvedValueOnce(jsonResponse({ detail: 'already exists' }, false, 409))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useFileManager())
    await waitFor(() => expect(result.current.listState.kind).toBe('success'))

    const file = new File(['abc'], 'dup.txt', { type: 'text/plain' })
    await act(async () => {
      await result.current.upload(file)
    })

    expect(result.current.uploadError).toBe(true)
    expect(result.current.uploading).toBe(false)
  })

  it('reloads the directory listing after a successful delete', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(STATUS_AVAILABLE))
      .mockResolvedValueOnce(
        jsonResponse({
          path: '',
          entries: [
            {
              path: 'gone.txt',
              name: 'gone.txt',
              is_directory: false,
              size_bytes: 1,
              modified_at: '2026-01-01T00:00:00Z',
            },
          ],
        }),
      )
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ path: '', entries: [] }))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useFileManager())
    await waitFor(() => expect(result.current.listState.kind).toBe('success'))

    await act(async () => {
      await result.current.remove('gone.txt')
    })

    await waitFor(() => {
      expect(result.current.listState.kind === 'success' && result.current.listState.data).toEqual(
        [],
      )
    })
  })
})
