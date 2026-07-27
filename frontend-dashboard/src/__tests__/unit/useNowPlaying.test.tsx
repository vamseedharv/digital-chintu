import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { useNowPlaying } from '../../api/useNowPlaying'
import { MediaControllerProvider } from '../../media/MediaControllerProvider'
import { useMediaControllerContext } from '../../media/useMediaControllerContext'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 503, json: async () => data }
}

function wrapper({ children }: { children: ReactNode }) {
  return <MediaControllerProvider>{children}</MediaControllerProvider>
}

function renderCombined() {
  return renderHook(() => ({ nowPlaying: useNowPlaying(), context: useMediaControllerContext() }), {
    wrapper,
  })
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

describe('useNowPlaying', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('returns null when nothing is active anywhere', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    const { result } = renderCombined()

    await waitFor(() => {
      expect(result.current.nowPlaying.state).toEqual({ kind: 'success', nowPlaying: null })
    })
  })

  it('returns Spotify info when the backend reports something playing', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(SPOTIFY_NOW_PLAYING)))

    const { result } = renderCombined()

    await waitFor(() => {
      expect(result.current.nowPlaying.state.kind).toBe('success')
    })
    const { state } = result.current.nowPlaying
    expect(state.kind === 'success' && state.nowPlaying?.sourceId).toBe('spotify')
    expect(state.kind === 'success' && state.nowPlaying?.title).toBe('Song')
  })

  it('returns YouTube info when only YouTube is active', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(null)))

    const { result } = renderCombined()

    await waitFor(() => {
      expect(result.current.nowPlaying.state.kind).toBe('success')
    })

    act(() => {
      result.current.context.setYoutubeNowPlaying({
        videoId: 'abc123',
        title: 'A Video',
        thumbnailUrl: null,
      })
    })

    await waitFor(() => {
      const { state } = result.current.nowPlaying
      expect(state.kind === 'success' && state.nowPlaying?.sourceId).toBe('youtube')
    })
  })

  it('switches to YouTube once it activates, even while Spotify is still playing', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(SPOTIFY_NOW_PLAYING)))

    const { result } = renderCombined()

    await waitFor(() => {
      const { state } = result.current.nowPlaying
      expect(state.kind === 'success' && state.nowPlaying?.sourceId).toBe('spotify')
    })

    act(() => {
      result.current.context.setYoutubeNowPlaying({
        videoId: 'abc123',
        title: 'A Video',
        thumbnailUrl: null,
      })
    })

    await waitFor(() => {
      const { state } = result.current.nowPlaying
      expect(state.kind === 'success' && state.nowPlaying?.sourceId).toBe('youtube')
    })
  })

  it('falls back to Spotify once YouTube stops, if Spotify is still active', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse(SPOTIFY_NOW_PLAYING)))

    const { result } = renderCombined()

    await waitFor(() => {
      const { state } = result.current.nowPlaying
      expect(state.kind === 'success' && state.nowPlaying?.sourceId).toBe('spotify')
    })

    act(() => {
      result.current.context.setYoutubeNowPlaying({
        videoId: 'abc123',
        title: 'A Video',
        thumbnailUrl: null,
      })
    })
    await waitFor(() => {
      const { state } = result.current.nowPlaying
      expect(state.kind === 'success' && state.nowPlaying?.sourceId).toBe('youtube')
    })

    act(() => {
      result.current.context.setYoutubeNowPlaying(null)
    })

    await waitFor(() => {
      const { state } = result.current.nowPlaying
      expect(state.kind === 'success' && state.nowPlaying?.sourceId).toBe('spotify')
    })
  })

  it('exposes an error state when the backend fetch fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    const { result } = renderCombined()

    await waitFor(() => {
      expect(result.current.nowPlaying.state.kind).toBe('error')
    })
  })
})
