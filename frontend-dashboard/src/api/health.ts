import { API_BASE_URL, apiGet } from './client'

export interface HealthResponse {
  status: string
  app_name: string
  environment: string
}

export function fetchHealth(): Promise<HealthResponse> {
  return apiGet<HealthResponse>('/api/v1/health')
}

export interface DependencyCheckResult {
  name: string
  healthy: boolean
  detail: string | null
}

export interface DetailedHealthResponse {
  status: string
  checks: DependencyCheckResult[]
}

// Not apiGet (044_Monitoring): a 503 here is a meaningful, well-formed
// response body (the degraded report itself, see
// app/api/v1/endpoints/health.py), not just an error to discard — apiGet
// would throw and discard it, so this reads the JSON regardless of
// response.ok. Deliberately public, the same posture as fetchHealth
// above — no credentials sent.
export async function fetchDetailedHealth(): Promise<DetailedHealthResponse> {
  const response = await fetch(`${API_BASE_URL}/api/v1/health/detailed`)
  return (await response.json()) as DetailedHealthResponse
}
