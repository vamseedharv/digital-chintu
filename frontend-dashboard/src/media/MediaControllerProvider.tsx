import { useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { MediaControllerContext } from './MediaControllerContext'
import type { YouTubeNowPlaying } from './MediaControllerContext'

// Mounted once at the app root (see main.tsx), alongside ThemeProvider/
// AppearanceProvider/I18nProvider — both the Dashboard (YouTubeWidget +
// NowPlayingTile) and the standalone /media route need the same
// YouTube-now-playing state, so it can't live inside either route's own
// component tree.
export function MediaControllerProvider({ children }: { children: ReactNode }) {
  const [youtubeNowPlaying, setYoutubeNowPlaying] = useState<YouTubeNowPlaying | null>(null)

  const value = useMemo(() => ({ youtubeNowPlaying, setYoutubeNowPlaying }), [youtubeNowPlaying])

  return <MediaControllerContext.Provider value={value}>{children}</MediaControllerContext.Provider>
}
