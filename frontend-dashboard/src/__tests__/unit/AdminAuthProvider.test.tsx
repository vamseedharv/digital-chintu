import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { AdminAuthProvider } from '../../admin/AdminAuthProvider'
import { useAdminAuthContext } from '../../admin/useAdminAuthContext'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 500) {
  return { ok, status, json: async () => data }
}

function wrapper({ children }: { children: ReactNode }) {
  return <AdminAuthProvider>{children}</AdminAuthProvider>
}

describe('AdminAuthProvider', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('reports unavailable when the admin panel is not configured', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ available: false, authenticated: false })),
    )

    const { result } = renderHook(() => useAdminAuthContext(), { wrapper })

    await waitFor(() => {
      expect(result.current.state).toEqual({ kind: 'unavailable' })
    })
  })

  it('reports unauthenticated when configured but no session exists', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ available: true, authenticated: false })),
    )

    const { result } = renderHook(() => useAdminAuthContext(), { wrapper })

    await waitFor(() => {
      expect(result.current.state).toEqual({ kind: 'unauthenticated' })
    })
  })

  it('reports authenticated when a valid session already exists on mount', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ available: true, authenticated: true })),
    )

    const { result } = renderHook(() => useAdminAuthContext(), { wrapper })

    await waitFor(() => {
      expect(result.current.state).toEqual({ kind: 'authenticated' })
    })
  })

  it('reports an error state when the status check itself fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    const { result } = renderHook(() => useAdminAuthContext(), { wrapper })

    await waitFor(() => {
      expect(result.current.state).toEqual({ kind: 'error' })
    })
  })

  it('login transitions to authenticated on success', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true, authenticated: false }))
      .mockResolvedValueOnce(jsonResponse({ authenticated: true }))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useAdminAuthContext(), { wrapper })
    await waitFor(() => expect(result.current.state).toEqual({ kind: 'unauthenticated' }))

    await act(async () => {
      await result.current.login('hunter2')
    })

    expect(result.current.state).toEqual({ kind: 'authenticated' })
  })

  it('login throws and leaves state unauthenticated on a wrong password', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true, authenticated: false }))
      .mockResolvedValueOnce(jsonResponse({ detail: 'Incorrect password' }, false, 401))
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useAdminAuthContext(), { wrapper })
    await waitFor(() => expect(result.current.state).toEqual({ kind: 'unauthenticated' }))

    await expect(result.current.login('wrong')).rejects.toThrow()
    expect(result.current.state).toEqual({ kind: 'unauthenticated' })
  })

  it('logout transitions back to unauthenticated', async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true, authenticated: true }))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
    vi.stubGlobal('fetch', fetchMock)

    const { result } = renderHook(() => useAdminAuthContext(), { wrapper })
    await waitFor(() => expect(result.current.state).toEqual({ kind: 'authenticated' }))

    await act(async () => {
      await result.current.logout()
    })

    expect(result.current.state).toEqual({ kind: 'unauthenticated' })
  })
})
