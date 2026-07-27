import { apiDelete, apiGet, apiPostNoContent, apiPut } from './client'

export interface SpotifyStatusResponse {
  configured: boolean
  connected: boolean
}

export interface SpotifyCredentialsStatusResponse {
  configured: boolean
}

export interface SpotifyAuthorizeUrlResponse {
  authorize_url: string
}

export interface PlaybackStateResponse {
  is_playing: boolean
  track_name: string | null
  artist_name: string | null
  album_name: string | null
  album_art_url: string | null
  progress_ms: number | null
  duration_ms: number | null
  device_name: string | null
}

export function fetchSpotifyStatus(): Promise<SpotifyStatusResponse> {
  return apiGet<SpotifyStatusResponse>('/api/v1/spotify/status')
}

// The client ID/secret are Secrets, not Settings — same "write-only,
// never echoed back" shape as weather.ts's setWeatherApiKey.
export function setSpotifyCredentials(
  clientId: string,
  clientSecret: string,
): Promise<SpotifyCredentialsStatusResponse> {
  return apiPut<SpotifyCredentialsStatusResponse>('/api/v1/spotify/credentials', {
    client_id: clientId,
    client_secret: clientSecret,
  })
}

export function deleteSpotifyCredentials(): Promise<void> {
  return apiDelete('/api/v1/spotify/credentials')
}

export function disconnectSpotify(): Promise<void> {
  return apiDelete('/api/v1/spotify/disconnect')
}

export function fetchSpotifyAuthorizeUrl(): Promise<SpotifyAuthorizeUrlResponse> {
  return apiGet<SpotifyAuthorizeUrlResponse>('/api/v1/spotify/authorize')
}

// `null` means "connected, but nothing is currently playing" — distinct
// from the fetch itself failing (see useSpotifyPlayback.ts).
export function fetchPlayback(): Promise<PlaybackStateResponse | null> {
  return apiGet<PlaybackStateResponse | null>('/api/v1/spotify/playback')
}

export function playSpotify(): Promise<void> {
  return apiPostNoContent('/api/v1/spotify/playback/play')
}

export function pauseSpotify(): Promise<void> {
  return apiPostNoContent('/api/v1/spotify/playback/pause')
}

export function nextSpotifyTrack(): Promise<void> {
  return apiPostNoContent('/api/v1/spotify/playback/next')
}

export function previousSpotifyTrack(): Promise<void> {
  return apiPostNoContent('/api/v1/spotify/playback/previous')
}
