import { API_BASE_URL, apiGet } from './client'

export interface PhotoStatusResponse {
  available: boolean
  slide_seconds: number
}

export interface PhotoResponse {
  id: string
}

export interface PhotoListResponse {
  photos: PhotoResponse[]
}

export function fetchPhotoStatus(): Promise<PhotoStatusResponse> {
  return apiGet<PhotoStatusResponse>('/api/v1/photos/status')
}

export function fetchPhotos(): Promise<PhotoListResponse> {
  return apiGet<PhotoListResponse>('/api/v1/photos')
}

// The image itself is served by the backend (a plain <img src>, not a
// fetch call this app's own ApiError/JSON handling applies to) — this
// just builds that URL from a photo id, mirroring how other widgets
// build a src from an external field (e.g. Spotify's album_art_url),
// except here the URL points back at our own API.
export function photoImageUrl(photoId: string): string {
  return `${API_BASE_URL}/api/v1/photos/${encodeURIComponent(photoId)}/image`
}
