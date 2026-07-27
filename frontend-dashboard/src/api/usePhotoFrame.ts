import { useEffect, useState } from 'react'
import { fetchPhotoStatus, fetchPhotos } from './photos'
import type { PhotoResponse } from './photos'

export type PhotoFrameState =
  | { kind: 'loading' }
  | { kind: 'unavailable' }
  | { kind: 'error' }
  | { kind: 'empty' }
  | { kind: 'success'; photo: PhotoResponse; total: number }

// Fetches the photo list once on mount (no polling — same "fetch on
// mount only" precedent every other read-only widget in this app
// already established), then advances through it on a client-side
// timer paced by the backend's own configured `slide_seconds` — no
// WebSocket/server push needed, since the list itself rarely changes
// while a slideshow is running.
export function usePhotoFrame(): PhotoFrameState {
  const [state, setState] = useState<PhotoFrameState>({ kind: 'loading' })
  const [photos, setPhotos] = useState<PhotoResponse[] | null>(null)
  const [slideSeconds, setSlideSeconds] = useState(8)
  const [index, setIndex] = useState(0)

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        const status = await fetchPhotoStatus()
        if (cancelled) return
        if (!status.available) {
          setState({ kind: 'unavailable' })
          return
        }
        setSlideSeconds(status.slide_seconds)
        const data = await fetchPhotos()
        if (cancelled) return
        if (data.photos.length === 0) {
          setState({ kind: 'empty' })
          return
        }
        setPhotos(data.photos)
        setIndex(0)
      } catch {
        if (!cancelled) setState({ kind: 'error' })
      }
    }

    void load()
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    if (!photos || photos.length === 0) return
    const photo = photos[index]
    if (!photo) return
    setState({ kind: 'success', photo, total: photos.length })
  }, [photos, index])

  useEffect(() => {
    if (!photos || photos.length <= 1) return
    const timer = setInterval(() => {
      setIndex((current) => (current + 1) % photos.length)
    }, slideSeconds * 1000)
    return () => clearInterval(timer)
  }, [photos, slideSeconds])

  return state
}
