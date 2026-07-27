import { render, screen, waitFor } from '@testing-library/react'
import { useEffect } from 'react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { MediaPage } from '../../routes/MediaPage'
import { MediaControllerProvider } from '../../media/MediaControllerProvider'
import { useMediaControllerContext } from '../../media/useMediaControllerContext'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 503, json: async () => data }
}

// Pre-seeds YouTube's shared "now playing" state before MediaPage mounts
// — mirrors what YouTubeWidget would have already done on the Dashboard
// before the user navigated here.
function YoutubeSeeder({ videoId, title }: { videoId: string; title: string }) {
  const { setYoutubeNowPlaying } = useMediaControllerContext()
  useEffect(() => {
    setYoutubeNowPlaying({ videoId, title, thumbnailUrl: null })
  }, [videoId, title, setYoutubeNowPlaying])
  return null
}

function renderPage(seedYoutube?: { videoId: string; title: string }) {
  return render(
    <MemoryRouter>
      <MediaControllerProvider>
        {seedYoutube && <YoutubeSeeder {...seedYoutube} />}
        <MediaPage />
      </MediaControllerProvider>
    </MemoryRouter>,
  )
}

const SPOTIFY_NOW_PLAYING = {
  source_id: 'spotify',
  source_label: 'Spotify',
  title: 'Song',
  subtitle: 'Artist',
  artwork_url: 'https://example.com/art.jpg',
  is_playing: true,
  supports_play: true,
  supports_pause: true,
  supports_next: true,
  supports_previous: true,
}

describe('MediaPage', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows the empty state when nothing is playing anywhere', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    renderPage()

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Nothing playing' })).toBeInTheDocument()
    })
  })

  it('embeds a real YouTube iframe when YouTube is the active source', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    renderPage({ videoId: 'abc123', title: 'A Great Video' })

    const iframe = await screen.findByTitle('A Great Video')
    expect(iframe).toHaveAttribute('src', 'https://www.youtube.com/embed/abc123?autoplay=1')
    expect(screen.getByText('A Great Video')).toBeInTheDocument()
  })

  it('shows bigger artwork and full transport controls for Spotify', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(SPOTIFY_NOW_PLAYING)))

    renderPage()

    await waitFor(() => {
      expect(screen.getByText('Song')).toBeInTheDocument()
    })
    expect(screen.getByText('Artist')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Pause' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Next' })).toBeInTheDocument()
    expect(screen.queryByTitle('Song')).not.toBeInTheDocument()
  })

  it('has a working back-to-dashboard link', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    renderPage()

    expect(screen.getByRole('link', { name: 'Back to dashboard' })).toHaveAttribute('href', '/')
  })
})
