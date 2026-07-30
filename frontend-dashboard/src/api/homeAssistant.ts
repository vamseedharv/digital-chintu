import { apiDelete, apiGet, apiPostNoContentWithBody, apiPut } from './client'

// 041_Home_Assistant's plugin API client — mirrors weather.ts/files.ts's
// own status+action split exactly, except every path here is namespaced
// under /api/v1/plugins/home-assistant (see plugins/home-assistant/router.py),
// not a core /api/v1/* path — this is the first dashboard widget backed
// by a plugin's own router rather than a core endpoint module.

export interface HomeAssistantStatusResponse {
  available: boolean
}

export interface HAEntityResponse {
  entity_id: string
  domain: string
  friendly_name: string | null
  state: string
  last_changed: string
}

export interface HAEntityListResponse {
  entities: HAEntityResponse[]
}

export interface HomeAssistantTokenStatusResponse {
  configured: boolean
}

export function fetchHomeAssistantStatus(): Promise<HomeAssistantStatusResponse> {
  return apiGet<HomeAssistantStatusResponse>('/api/v1/plugins/home-assistant/status')
}

export function fetchHomeAssistantEntities(domain?: string): Promise<HAEntityListResponse> {
  const query = domain ? `?domain=${encodeURIComponent(domain)}` : ''
  return apiGet<HAEntityListResponse>(`/api/v1/plugins/home-assistant/entities${query}`)
}

export function callHomeAssistantService(
  domain: string,
  service: string,
  entityId?: string,
): Promise<void> {
  return apiPostNoContentWithBody(
    `/api/v1/plugins/home-assistant/services/${encodeURIComponent(domain)}/${encodeURIComponent(service)}`,
    entityId ? { entity_id: entityId } : {},
  )
}

// The long-lived access token is a Secret, not a Setting — same
// write-only shape as weather.ts's setWeatherApiKey.
export function setHomeAssistantToken(token: string): Promise<HomeAssistantTokenStatusResponse> {
  return apiPut<HomeAssistantTokenStatusResponse>('/api/v1/plugins/home-assistant/token', {
    token,
  })
}

export function deleteHomeAssistantToken(): Promise<void> {
  return apiDelete('/api/v1/plugins/home-assistant/token')
}
