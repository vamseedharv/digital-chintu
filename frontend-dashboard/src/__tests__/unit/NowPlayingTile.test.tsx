import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { NowPlayingTile } from '../../components/dashboard/NowPlayingTile'
import { MediaControllerProvider } from '../../media/MediaControllerProvider'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 503, json: async () => data }
}

function renderTile() {
  return render(
    <MemoryRouter>
      <MediaControllerProvider>
        <NowPlayingTile />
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
  is_playing: false,
  supports_play: true,
  supports_pause: true,
  supports_next: true,
  supports_previous: true,
}

describe('NowPlayingTile', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the title', () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    renderTile()

    expect(screen.getByRole('heading', { level: 2, name: 'Now Playing' })).toBeInTheDocument()
  })

  it('shows the empty state when nothing is playing anywhere', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    renderTile()

    await waitFor(() => {
      expect(screen.getByText('Nothing playing yet')).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Open media view' })).toHaveAttribute('href', '/media')
  })

  it('shows Spotify details and all four transport controls when Spotify is active', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(SPOTIFY_NOW_PLAYING)))

    renderTile()

    await waitFor(() => {
      expect(screen.getByText('Song')).toBeInTheDocument()
    })
    expect(screen.getByText('Artist')).toBeInTheDocument()
    expect(screen.getByText('Spotify')).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Previous' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Play' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Next' })).toBeInTheDocument()
    expect(screen.queryByRole('button', { name: 'Stop' })).not.toBeInTheDocument()
  })

  it('toggles play/pause and refetches after the command resolves', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(SPOTIFY_NOW_PLAYING))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => undefined })
      .mockResolvedValueOnce(jsonResponse({ ...SPOTIFY_NOW_PLAYING, is_playing: true }))
    vi.stubGlobal('fetch', fetchMock)

    renderTile()

    const playButton = await screen.findByRole('button', { name: 'Play' })
    await user.click(playButton)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Pause' })).toBeInTheDocument()
    })
    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('/api/v1/media/play'),
      expect.objectContaining({ method: 'POST' }),
    )
  })

  it('shows an error message when the now-playing fetch fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    renderTile()

    await waitFor(() => {
      expect(screen.getByText('Could not load now playing.')).toBeInTheDocument()
    })
  })
})
