import { API_BASE_URL, ApiError } from './client'

export interface UserResponse {
  id: number
  username: string
  display_name: string
  avatar_color: string
  created_at: string
}

export interface AuthStatusResponse {
  available: boolean
  authenticated: boolean
  user: UserResponse | null
}

export interface UserCreate {
  username: string
  password: string
  display_name: string
  avatar_color: string
}

export interface UserProfileUpdate {
  display_name?: string
  avatar_color?: string
  password?: string
}

export interface UserSettingsUpdate {
  // `null` clears the override back to the household default — the
  // same clearable-to-null convention api/settings.ts's own
  // google_calendar_ics_url/weather_location already use.
  theme?: 'light' | 'dark' | 'system' | null
  tts_voice?: string | null
  default_language?: string | null
}

// The caller's own raw, unmerged overrides — `null` means "no override
// set", distinct from an override that happens to equal the household
// default (which GET /api/v1/settings's merged view alone can't tell
// apart). Used to render the profile-editing form's current state, not
// for driving the app's actual theme/voice/language (that's still
// GET /api/v1/settings — see api/settings.ts's fetchSettings).
export interface UserSettingsResponse {
  theme: 'light' | 'dark' | 'system' | null
  tts_voice: string | null
  default_language: string | null
}

// A dedicated fetch wrapper, not api/client.ts's shared apiGet/apiPost
// helpers — same reasoning api/admin.ts's own adminFetch already
// established: these requests need `credentials: 'include'` so the
// browser sends/accepts the user session cookie across the frontend's
// :5173 <-> backend's :8000 origin split.
async function usersFetch<T>(path: string, init?: RequestInit): Promise<T> {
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

export function fetchAuthStatus(): Promise<AuthStatusResponse> {
  return usersFetch<AuthStatusResponse>('/api/v1/auth/status')
}

export function login(username: string, password: string): Promise<{ user: UserResponse }> {
  return usersFetch('/api/v1/auth/login', {
    method: 'POST',
    body: JSON.stringify({ username, password }),
  })
}

export function logout(): Promise<void> {
  return usersFetch('/api/v1/auth/logout', { method: 'POST' })
}

export function fetchUsers(): Promise<{ users: UserResponse[] }> {
  return usersFetch<{ users: UserResponse[] }>('/api/v1/users')
}

export function createUser(body: UserCreate): Promise<UserResponse> {
  return usersFetch<UserResponse>('/api/v1/users', {
    method: 'POST',
    body: JSON.stringify(body),
  })
}

export function updateCurrentUser(body: UserProfileUpdate): Promise<UserResponse> {
  return usersFetch<UserResponse>('/api/v1/users/me', {
    method: 'PATCH',
    body: JSON.stringify(body),
  })
}

export function deleteCurrentUser(): Promise<void> {
  return usersFetch('/api/v1/users/me', { method: 'DELETE' })
}

export function fetchCurrentUserSettings(): Promise<UserSettingsResponse> {
  return usersFetch<UserSettingsResponse>('/api/v1/users/me/settings')
}

export function updateCurrentUserSettings(body: UserSettingsUpdate): Promise<void> {
  return usersFetch('/api/v1/users/me/settings', {
    method: 'PUT',
    body: JSON.stringify(body),
  })
}
