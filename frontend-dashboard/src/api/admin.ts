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

export interface BackupManifest {
  format_version: number
  created_at: string
  app_version: string
  alembic_revision: string | null
  table_counts: Record<string, number>
  file_count: number
}

export interface BackupRestoreResponse {
  manifest: BackupManifest
  restored_at: string
}

export interface LogEntry {
  timestamp: string
  level: string
  logger_name: string
  request_id: string
  message: string
}

export interface AdminLogsResponse {
  level: string
  entries: LogEntry[]
}

export interface AdminMetricsResponse {
  uptime_seconds: number
  requests_total: number
  requests_by_status_class: Record<string, number>
  errors_total: number
  error_rate: number
  requests_per_minute: number
  errors_per_minute: number
  window_seconds: number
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

// Not adminFetch — that helper always calls response.json(), but this
// response body is a zip archive, not JSON.
export async function downloadBackup(): Promise<Blob> {
  const response = await fetch(`${API_BASE_URL}/api/v1/admin/backup`, {
    credentials: 'include',
  })
  if (!response.ok) {
    throw new ApiError('Request to /api/v1/admin/backup failed', response.status)
  }
  return await response.blob()
}

// Not adminFetch either — this is a multipart/form-data upload, so it
// must omit the Content-Type header (the browser sets its own boundary),
// unlike adminFetch's unconditional JSON header.
export async function restoreBackup(file: File): Promise<BackupRestoreResponse> {
  const formData = new FormData()
  formData.append('archive', file)
  const response = await fetch(`${API_BASE_URL}/api/v1/admin/backup/restore`, {
    method: 'POST',
    credentials: 'include',
    body: formData,
  })
  if (!response.ok) {
    throw new ApiError('Request to /api/v1/admin/backup/restore failed', response.status)
  }
  return (await response.json()) as BackupRestoreResponse
}

export function fetchAdminLogs(options?: {
  level?: string
  limit?: number
}): Promise<AdminLogsResponse> {
  const params = new URLSearchParams()
  if (options?.level) params.set('level', options.level)
  if (options?.limit) params.set('limit', String(options.limit))
  const query = params.toString()
  return adminFetch<AdminLogsResponse>(`/api/v1/admin/logs${query ? `?${query}` : ''}`)
}

export function fetchAdminMetrics(): Promise<AdminMetricsResponse> {
  return adminFetch<AdminMetricsResponse>('/api/v1/admin/metrics')
}

export function updateAdminLogLevel(level: string): Promise<{ level: string }> {
  return adminFetch('/api/v1/admin/logs/level', {
    method: 'PATCH',
    body: JSON.stringify({ level }),
  })
}
