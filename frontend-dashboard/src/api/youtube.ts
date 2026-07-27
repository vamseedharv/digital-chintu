import { apiDelete, apiGet, apiPost, apiPut } from './client'

export interface YouTubeStatusResponse {
  available: boolean
}

export interface VideoResultItem {
  video_id: string
  title: string
  channel_title: string
  thumbnail_url: string
  published_at: string
}

export interface YouTubeSearchResponse {
  query: string
  results: VideoResultItem[]
}

export interface YouTubeApiKeyStatusResponse {
  configured: boolean
}

export function fetchYouTubeStatus(): Promise<YouTubeStatusResponse> {
  return apiGet<YouTubeStatusResponse>('/api/v1/youtube/status')
}

export function searchYouTube(query: string): Promise<YouTubeSearchResponse> {
  return apiPost<YouTubeSearchResponse>('/api/v1/youtube/search', { query })
}

// The API key is a Secret, not a Setting — it goes through its own
// dedicated endpoint rather than PATCH /api/v1/settings, and this call
// never gets the plaintext value back (see backend/app/api/v1/endpoints/
// youtube.py's own docstring). Mirrors weather.ts's setWeatherApiKey.
export function setYouTubeApiKey(apiKey: string): Promise<YouTubeApiKeyStatusResponse> {
  return apiPut<YouTubeApiKeyStatusResponse>('/api/v1/youtube/api-key', { api_key: apiKey })
}

export function deleteYouTubeApiKey(): Promise<void> {
  return apiDelete('/api/v1/youtube/api-key')
}
