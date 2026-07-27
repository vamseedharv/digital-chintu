import { apiGet, apiPostNoContent } from './client'

export interface NowPlayingResponse {
  source_id: string
  source_label: string
  title: string
  subtitle: string | null
  artwork_url: string | null
  is_playing: boolean
  supports_play: boolean
  supports_pause: boolean
  supports_next: boolean
  supports_previous: boolean
}

// `null` means "nothing is currently playing on any configured
// backend-authoritative source" — distinct from the fetch itself
// failing, same shape spotify.ts's own fetchPlayback already
// established (see backend/app/api/v1/endpoints/media.py's own
// docstring for why YouTube never appears here).
export function fetchNowPlaying(): Promise<NowPlayingResponse | null> {
  return apiGet<NowPlayingResponse | null>('/api/v1/media/now-playing')
}

export function playMedia(): Promise<void> {
  return apiPostNoContent('/api/v1/media/play')
}

export function pauseMedia(): Promise<void> {
  return apiPostNoContent('/api/v1/media/pause')
}

export function nextMedia(): Promise<void> {
  return apiPostNoContent('/api/v1/media/next')
}

export function previousMedia(): Promise<void> {
  return apiPostNoContent('/api/v1/media/previous')
}
