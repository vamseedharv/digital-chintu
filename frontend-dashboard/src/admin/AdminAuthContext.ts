import { createContext } from 'react'

// 'unavailable' means ADMIN_PASSWORD isn't configured on the backend
// (see docs/features/048_Admin_Panel.md) — distinct from 'error', a
// transient failure (e.g. the backend being unreachable) reaching the
// status endpoint at all.
export type AdminAuthState =
  | { kind: 'loading' }
  | { kind: 'unavailable' }
  | { kind: 'unauthenticated' }
  | { kind: 'authenticated' }
  | { kind: 'error' }

export interface AdminAuthContextValue {
  state: AdminAuthState
  // Throws (ApiError) on failure — the login form itself owns the
  // submitting/error-message UI around that, not this context.
  login: (password: string) => Promise<void>
  logout: () => Promise<void>
}

export const AdminAuthContext = createContext<AdminAuthContextValue | undefined>(undefined)
