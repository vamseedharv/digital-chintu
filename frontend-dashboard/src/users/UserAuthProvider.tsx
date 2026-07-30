import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import {
  createUser as apiCreateUser,
  fetchAuthStatus,
  fetchUsers,
  login as apiLogin,
  logout as apiLogout,
} from '../api/users'
import type { UserCreate } from '../api/users'
import { UserAuthContext } from './UserAuthContext'
import type { UserAuthState } from './UserAuthContext'

// Mounted at the app root (main.tsx), unlike AdminAuthProvider (scoped
// to just the /admin route) — a household member's active profile
// affects the whole app (Dashboard, Settings, Conversation), not one
// operator-only surface. See components/profile/ProfileSwitcher.tsx for
// the UI this drives.
export function UserAuthProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<UserAuthState>({ kind: 'loading' })

  const refresh = useCallback(async () => {
    try {
      const [status, usersList] = await Promise.all([fetchAuthStatus(), fetchUsers()])
      setState({
        kind: 'ready',
        available: status.available,
        authenticated: status.authenticated,
        user: status.user,
        users: usersList.users,
      })
    } catch {
      setState({ kind: 'error' })
    }
  }, [])

  useEffect(() => {
    void refresh()
  }, [refresh])

  const login = useCallback(async (username: string, password: string) => {
    await apiLogin(username, password)
    window.location.reload()
  }, [])

  const logout = useCallback(async () => {
    await apiLogout()
    window.location.reload()
  }, [])

  const createUser = useCallback(async (body: UserCreate) => {
    await apiCreateUser(body)
    // Creating a profile doesn't itself start a session (see
    // app/api/v1/endpoints/users.py's create_user_endpoint) — log the
    // new profile in immediately with the same credentials so "add a
    // profile" reads as one action, not two.
    await apiLogin(body.username, body.password)
    window.location.reload()
  }, [])

  const value = useMemo(
    () => ({ state, login, logout, createUser, refresh }),
    [state, login, logout, createUser, refresh],
  )

  return <UserAuthContext.Provider value={value}>{children}</UserAuthContext.Provider>
}
