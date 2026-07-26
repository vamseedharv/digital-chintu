import { apiDelete, apiGet, apiPut } from './client'

export interface WeatherStatusResponse {
  available: boolean
}

export interface CurrentConditionsResponse {
  temperature_c: number
  feels_like_c: number
  condition: string
  description: string
  humidity_pct: number
  wind_speed_ms: number
  icon: string
  observed_at: string
}

export interface ForecastPeriodResponse {
  at: string
  temperature_c: number
  condition: string
  description: string
  icon: string
}

export interface WeatherSnapshotResponse {
  location: string
  current: CurrentConditionsResponse
  forecast: ForecastPeriodResponse[]
}

export interface WeatherApiKeyStatusResponse {
  configured: boolean
}

export function fetchWeatherStatus(): Promise<WeatherStatusResponse> {
  return apiGet<WeatherStatusResponse>('/api/v1/weather/status')
}

export function fetchCurrentWeather(): Promise<WeatherSnapshotResponse> {
  return apiGet<WeatherSnapshotResponse>('/api/v1/weather/current')
}

// The API key is a Secret, not a Setting — it goes through its own
// dedicated endpoint rather than PATCH /api/v1/settings, and this call
// never gets the plaintext value back (see backend/app/api/v1/endpoints/
// weather.py's own docstring). `apiPut` mirrors `apiPatch`'s shape.
export function setWeatherApiKey(apiKey: string): Promise<WeatherApiKeyStatusResponse> {
  return apiPut<WeatherApiKeyStatusResponse>('/api/v1/weather/api-key', { api_key: apiKey })
}

export function deleteWeatherApiKey(): Promise<void> {
  return apiDelete('/api/v1/weather/api-key')
}
