import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { SpotifyWidget } from '../../components/dashboard/SpotifyWidget'
import type { PlaybackStateResponse } from '../../api/spotify'

function jsonResponse(data: unknown, ok = true, status = ok ? 200 : 503) {
  return { ok, status, json: async () => data }
}

function playback(overrides: Partial<PlaybackStateResponse> = {}): PlaybackStateResponse {
  return {
    is_playing: false,
    track_name: 'Song Title',
    artist_name: 'Artist Name',
    album_name: 'Album Title',
    album_art_url: null,
    progress_ms: 1000,
    duration_ms: 200000,
    device_name: 'Kitchen speaker',
    ...overrides,
  }
}

describe('SpotifyWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the title', () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    render(<SpotifyWidget />)

    expect(screen.getByRole('heading', { level: 2, name: 'Spotify' })).toBeInTheDocument()
  })

  it('shows an unconfigured hint when unavailable (503)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(jsonResponse({ detail: 'not configured' }, false)),
    )

    render(<SpotifyWidget />)

    await waitFor(() => {
      expect(screen.getByText(/Spotify isn't connected/)).toBeInTheDocument()
    })
  })

  it('shows a nothing-playing message when connected but idle', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    render(<SpotifyWidget />)

    await waitFor(() => {
      expect(screen.getByText('Nothing playing right now.')).toBeInTheDocument()
    })
  })

  it('shows the current track and artist', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(playback())))

    render(<SpotifyWidget />)

    await waitFor(() => {
      expect(screen.getByText('Song Title')).toBeInTheDocument()
    })
    expect(screen.getByText('Artist Name')).toBeInTheDocument()
  })

  it('shows a Play button when paused and a Pause button after clicking it', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(playback({ is_playing: false })))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => ({}) })
      .mockResolvedValueOnce(jsonResponse(playback({ is_playing: true })))
    vi.stubGlobal('fetch', fetchMock)

    render(<SpotifyWidget />)

    const playButton = await screen.findByRole('button', { name: 'Play' })
    await user.click(playButton)

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Pause' })).toBeInTheDocument()
    })
    const [url, requestInit] = fetchMock.mock.calls[1] as [string, RequestInit]
    expect(url).toContain('/spotify/playback/play')
    expect(requestInit).toMatchObject({ method: 'POST' })
  })

  it('calls next/previous track endpoints', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse(playback()))
      .mockResolvedValueOnce({ ok: true, status: 204, json: async () => ({}) })
      .mockResolvedValueOnce(jsonResponse(playback()))
    vi.stubGlobal('fetch', fetchMock)

    render(<SpotifyWidget />)

    const nextButton = await screen.findByRole('button', { name: 'Next track' })
    await user.click(nextButton)

    await waitFor(() => {
      const [url] = fetchMock.mock.calls[1] as [string, RequestInit]
      expect(url).toContain('/spotify/playback/next')
    })
  })

  it('shows a generic error message when the fetch fails outright', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<SpotifyWidget />)

    await waitFor(() => {
      expect(screen.getByText('Could not load Spotify.')).toBeInTheDocument()
    })
  })
})
