import { useState } from 'react'
import { photoImageUrl } from '../../api/photos'
import { usePhotoFrame } from '../../api/usePhotoFrame'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'

interface PhotoFrameSlideshowProps {
  className?: string
}

// The real slideshow content, shared between the dashboard's on-page
// PhotoFramePanel (40% width) and the fullscreen PhotoFramePage — both
// need the same state-fetching/rotation/crossfade logic at a different
// size, so it lives here once. Deliberately renders only the image (or
// a status message) — the caller supplies its own outer chrome
// (rounded corners, border, expand/close buttons, captions), since the
// two surfaces' decoration differs enough that a single shared
// container wouldn't fit both cleanly.
export function PhotoFrameSlideshow({ className }: PhotoFrameSlideshowProps) {
  const { t } = useTranslation()
  const state = usePhotoFrame()
  // Tracks *which* photo id has actually finished loading — `visible`
  // below is derived by comparing this to the current photo, rather
  // than toggled by a separate "reset on change" effect. That avoids a
  // real ordering race: an effect-based reset runs in React's passive-
  // effects pass, *after* ref callbacks — so if the new image happened
  // to load from cache before that effect ran, the reset would
  // clobber the "already loaded" signal and the photo would be stuck
  // invisible forever. Deriving `visible` from a plain comparison has
  // no such ordering to get wrong.
  const [loadedId, setLoadedId] = useState<string | null>(null)

  const currentId = state.kind === 'success' ? state.photo.id : null
  const visible = currentId !== null && loadedId === currentId

  // Two paths mark a photo "loaded", covering both timings: `onLoad`
  // for an image that's still fetching/decoding, and this ref callback
  // (which runs at mount/commit time, checking `complete` directly)
  // for one served from cache that may have already finished loading
  // before `onLoad` could be attached. Neither depends on
  // requestAnimationFrame, which only fires while the page is actively
  // compositing frames — browsers routinely suspend that for a
  // backgrounded/minimized/non-visible tab, exactly the situation an
  // "ambient display" kiosk screen can end up in.
  function markLoadedIfComplete(node: HTMLImageElement | null) {
    if (node?.complete && currentId) setLoadedId(currentId)
  }

  if (state.kind === 'loading') {
    return (
      <div className={className}>
        <span className="sr-only" role="status">
          {t('photoFrame.loadingSrOnly')}
        </span>
      </div>
    )
  }

  if (state.kind === 'unavailable' || state.kind === 'error' || state.kind === 'empty') {
    const message =
      state.kind === 'unavailable'
        ? t('photoFrame.unavailable')
        : state.kind === 'empty'
          ? t('photoFrame.empty')
          : t('photoFrame.loadError')
    return (
      <div className={`flex items-center justify-center text-center ${className ?? ''}`}>
        <Text variant="muted" role={state.kind === 'error' ? 'alert' : undefined}>
          {message}
        </Text>
      </div>
    )
  }

  return (
    <img
      key={state.photo.id}
      src={photoImageUrl(state.photo.id)}
      alt={t('photoFrame.imageAlt')}
      onLoad={() => setLoadedId(state.photo.id)}
      ref={markLoadedIfComplete}
      className={`object-cover transition-opacity duration-1000 ${visible ? 'opacity-100' : 'opacity-0'} ${className ?? ''}`}
    />
  )
}
