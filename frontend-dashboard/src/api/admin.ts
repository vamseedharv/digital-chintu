import { API_BASE_URL, ApiError } from './client'

export interface AdminAuthStatusResponse {
  available: boolean
  authenticated: boolean
}

export interface AdminFeatureStatus {
  name: string
  available: boolean
}

export interface AdminOverviewResponse {
  app_name: string
  environment: string
  debug: boolean
  features: AdminFeatureStatus[]
  plugin_count: number
}

// A dedicated fetch wrapper, not api/client.ts's shared apiGet/apiPost
// helpers — this is the only feature in the app whose requests need
// `credentials: 'include'` (so the browser sends/accepts the admin
// session cookie across the frontend's :5173 <-> backend's :8000 origin
// split), and adding that unconditionally to the shared helpers would
// change behavior for every other, unauthenticated endpoint in this app
// for no reason.
async function adminFetch<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(`${API_BASE_URL}${path}`, {
    ...init,
    credentials: 'include',
    headers: init?.body ? { 'Content-Type': 'application/json' } : undefined,
  })

  if (!response.ok) {
    throw new ApiError(`Request to ${path} failed`, response.status)
  }
  if (response.status === 204) {
    return undefined as T
  }
  return (await response.json()) as T
}

export function fetchAdminAuthStatus(): Promise<AdminAuthStatusResponse> {
  return adminFetch<AdminAuthStatusResponse>('/api/v1/admin/auth/status')
}

export function adminLogin(password: string): Promise<{ authenticated: boolean }> {
  return adminFetch('/api/v1/admin/auth/login', {
    method: 'POST',
    body: JSON.stringify({ password }),
  })
}

export function adminLogout(): Promise<void> {
  return adminFetch('/api/v1/admin/auth/logout', { method: 'POST' })
}

export function fetchAdminOverview(): Promise<AdminOverviewResponse> {
  return adminFetch<AdminOverviewResponse>('/api/v1/admin/overview')
}
