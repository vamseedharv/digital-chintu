import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { adminLogin, adminLogout, fetchAdminAuthStatus } from '../api/admin'
import { AdminAuthContext } from './AdminAuthContext'
import type { AdminAuthState } from './AdminAuthContext'

// Scoped to the /admin route tree only (see app/router.tsx) — unlike
// NotificationCenterProvider, nothing outside the admin surface itself
// ever needs to know whether an admin session is active, so this has no
// reason to mount at the app root.
export function AdminAuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AdminAuthState>({ kind: 'loading' })

  const refresh = useCallback(async () => {
    try {
      const status = await fetchAdminAuthStatus()
      if (!status.available) {
        setState({ kind: 'unavailable' })
      } else {
        setState(status.authenticated ? { kind: 'authenticated' } : { kind: 'unauthenticated' })
      }
    } catch {
      setState({ kind: 'error' })
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const login = useCallback(async (password: string) => {
    await adminLogin(password)
    setState({ kind: 'authenticated' })
  }, [])

  const logout = useCallback(async () => {
    await adminLogout()
    setState({ kind: 'unauthenticated' })
  }, [])

  const value = useMemo(() => ({ state, login, logout }), [state, login, logout])

  return <AdminAuthContext.Provider value={value}>{children}</AdminAuthContext.Provider>
}
