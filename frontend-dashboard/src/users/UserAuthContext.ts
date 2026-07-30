import { createContext } from 'react'
import type { UserCreate, UserResponse } from '../api/users'

export type UserAuthState =
  | { kind: 'loading' }
  | {
      kind: 'ready'
      available: boolean
      authenticated: boolean
      user: UserResponse | null
      users: UserResponse[]
    }
  | { kind: 'error' }

export interface UserAuthContextValue {
  state: UserAuthState
  // Each of these reloads the page on success — the simplest way to
  // guarantee every independent useSettings() caller across the app
  // (theming, i18n, voice settings) picks up the newly-active profile's
  // overrides in one shot, rather than each having to know how to
  // refetch itself. Throws (ApiError) on failure — the caller UI owns
  // its own submitting/error-message state around that.
  login: (username: string, password: string) => Promise<void>
  logout: () => Promise<void>
  createUser: (body: UserCreate) => Promise<void>
  refresh: () => Promise<void>
}

export const UserAuthContext = createContext<UserAuthContextValue | undefined>(undefined)
