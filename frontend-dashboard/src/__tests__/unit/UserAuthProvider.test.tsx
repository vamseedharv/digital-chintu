import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { UserAuthProvider } from '../../users/UserAuthProvider'
import { useUserAuthContext } from '../../users/useUserAuthContext'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 500) {
  return { ok, status, json: async () => data }
}

function wrapper({ children }: { children: ReactNode }) {
  return <UserAuthProvider>{children}</UserAuthProvider>
}

const ALICE = { id: 1, username: 'alice', display_name: 'Alice', avatar_color: '#ff0000' }

describe('UserAuthProvider', () => {
  let reloadSpy: ReturnType<typeof vi.fn>

  beforeEach(() => {
    reloadSpy = vi.fn()
    vi.stubGlobal('location', { ...window.location, reload: reloadSpy })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('loads the auth status and user list on mount', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/auth/status')) {
          return Promise.resolve(
            jsonResponse({ available: true, authenticated: true, user: ALICE }),
          )
        }
        if (url.includes('/users')) {
          return Promise.resolve(jsonResponse({ users: [ALICE] }))
        }
        return Promise.resolve(jsonResponse({}))
      }),
    )

    const { result } = renderHook(() => useUserAuthContext(), { wrapper })

    await waitFor(() => {
      expect(result.current.state).toEqual({
        kind: 'ready',
        available: true,
        authenticated: true,
        user: ALICE,
        users: [ALICE],
      })
    })
  })

  it('reports an error state when the status check itself fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    const { result } = renderHook(() => useUserAuthContext(), { wrapper })

    await waitFor(() => {
      expect(result.current.state).toEqual({ kind: 'error' })
    })
  })

  it('login reloads the page on success', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/auth/login')) {
          return Promise.resolve(jsonResponse({ authenticated: true, user: ALICE }))
        }
        return Promise.resolve(jsonResponse({ available: true, authenticated: false, user: null }))
      }),
    )

    const { result } = renderHook(() => useUserAuthContext(), { wrapper })
    await waitFor(() => expect(result.current.state.kind).toBe('ready'))

    await act(async () => {
      await result.current.login('alice', 'hunter22')
    })

    expect(reloadSpy).toHaveBeenCalledTimes(1)
  })

  it('login rejects and does not reload on the wrong password', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/auth/login')) {
          return Promise.resolve(jsonResponse({ detail: 'Incorrect' }, false, 401))
        }
        return Promise.resolve(jsonResponse({ available: true, authenticated: false, user: null }))
      }),
    )

    const { result } = renderHook(() => useUserAuthContext(), { wrapper })
    await waitFor(() => expect(result.current.state.kind).toBe('ready'))

    await expect(result.current.login('alice', 'wrong')).rejects.toThrow()
    expect(reloadSpy).not.toHaveBeenCalled()
  })

  it('logout reloads the page on success', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string) => {
        if (url.includes('/auth/logout')) {
          return Promise.resolve({ ok: true, status: 204, json: async () => undefined })
        }
        return Promise.resolve(jsonResponse({ available: true, authenticated: true, user: ALICE }))
      }),
    )

    const { result } = renderHook(() => useUserAuthContext(), { wrapper })
    await waitFor(() => expect(result.current.state.kind).toBe('ready'))

    await act(async () => {
      await result.current.logout()
    })

    expect(reloadSpy).toHaveBeenCalledTimes(1)
  })

  it('createUser creates the profile, logs in, then reloads the page', async () => {
    const calls: string[] = []
    vi.stubGlobal(
      'fetch',
      vi.fn().mockImplementation((url: string, init?: RequestInit) => {
        calls.push(`${init?.method ?? 'GET'} ${url}`)
        if (init?.method === 'POST' && url.includes('/api/v1/users') && !url.includes('login')) {
          return Promise.resolve(jsonResponse(ALICE, true, 201))
        }
        if (url.includes('/auth/login')) {
          return Promise.resolve(jsonResponse({ authenticated: true, user: ALICE }))
        }
        return Promise.resolve(jsonResponse({ available: false, authenticated: false, user: null }))
      }),
    )

    const { result } = renderHook(() => useUserAuthContext(), { wrapper })
    await waitFor(() => expect(result.current.state.kind).toBe('ready'))

    await act(async () => {
      await result.current.createUser({
        username: 'alice',
        password: 'hunter22',
        display_name: 'Alice',
        avatar_color: '#ff0000',
      })
    })

    expect(calls.some((c) => c.startsWith('POST') && c.includes('/api/v1/users') && !c.includes('login'))).toBe(true)
    expect(calls.some((c) => c.includes('/auth/login'))).toBe(true)
    expect(reloadSpy).toHaveBeenCalledTimes(1)
  })
})
