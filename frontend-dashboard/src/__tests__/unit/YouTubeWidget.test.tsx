import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { YouTubeWidget } from '../../components/dashboard/YouTubeWidget'
import { MediaControllerProvider } from '../../media/MediaControllerProvider'

function jsonResponse(data: unknown, ok = true) {
  return { ok, status: ok ? 200 : 503, json: async () => data }
}

// YouTubeWidget reads/writes its "now playing" selection through
// MediaControllerContext (028_Media_Controller), not local state — see
// that component's own docstring — so every render needs a real
// provider, not just a bare render.
function renderWidget() {
  return render(
    <MediaControllerProvider>
      <YouTubeWidget />
    </MediaControllerProvider>,
  )
}

describe('YouTubeWidget', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders a search box', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ available: true })))

    renderWidget()

    expect(screen.getByRole('heading', { level: 2, name: 'YouTube' })).toBeInTheDocument()
    expect(screen.getByPlaceholderText('Search YouTube…')).toBeInTheDocument()
  })

  it('shows an unavailable hint upfront when not configured', async () => {
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(jsonResponse({ available: false })))

    renderWidget()

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/isn't connected yet/)
    })
  })

  it('submits a query and shows the results', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true }))
      .mockResolvedValueOnce(
        jsonResponse({
          query: 'space cats',
          results: [
            {
              video_id: 'abc123',
              title: 'Space Cats Compilation',
              channel_title: 'Cat Channel',
              thumbnail_url: 'https://i.ytimg.com/vi/abc123/mqdefault.jpg',
              published_at: '2026-01-15T10:30:00Z',
            },
          ],
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    renderWidget()

    await user.type(screen.getByPlaceholderText('Search YouTube…'), 'space cats')
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await waitFor(() => {
      expect(screen.getByText('Space Cats Compilation')).toBeInTheDocument()
    })
    expect(screen.getByText('Cat Channel')).toBeInTheDocument()
  })

  it('shows a "no results" message when the search returns nothing', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true }))
      .mockResolvedValueOnce(jsonResponse({ query: 'asdkfjh', results: [] }))
    vi.stubGlobal('fetch', fetchMock)

    renderWidget()

    await user.type(screen.getByPlaceholderText('Search YouTube…'), 'asdkfjh')
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await waitFor(() => {
      expect(screen.getByText('No results for "asdkfjh".')).toBeInTheDocument()
    })
  })

  it('shows the unavailable message when the search itself returns 503', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true }))
      .mockResolvedValueOnce(jsonResponse({ detail: 'not configured' }, false))
    vi.stubGlobal('fetch', fetchMock)

    renderWidget()

    await user.type(screen.getByPlaceholderText('Search YouTube…'), 'space cats')
    await user.click(screen.getByRole('button', { name: 'Search' }))

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent(/isn't connected yet/)
    })
  })

  it('does not submit a blank query', async () => {
    const fetchMock = vi.fn().mockResolvedValue(jsonResponse({ available: true }))
    vi.stubGlobal('fetch', fetchMock)

    renderWidget()

    await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(1))
    expect(screen.getByRole('button', { name: 'Search' })).toBeDisabled()
  })

  it('embeds an iframe player when a result is selected, and can go back', async () => {
    const user = userEvent.setup()
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(jsonResponse({ available: true }))
      .mockResolvedValueOnce(
        jsonResponse({
          query: 'space cats',
          results: [
            {
              video_id: 'abc123',
              title: 'Space Cats Compilation',
              channel_title: 'Cat Channel',
              thumbnail_url: 'https://i.ytimg.com/vi/abc123/mqdefault.jpg',
              published_at: '2026-01-15T10:30:00Z',
            },
          ],
        }),
      )
    vi.stubGlobal('fetch', fetchMock)

    renderWidget()

    await user.type(screen.getByPlaceholderText('Search YouTube…'), 'space cats')
    await user.click(screen.getByRole('button', { name: 'Search' }))

    const resultButton = await screen.findByRole('button', { name: /Space Cats Compilation/ })
    await user.click(resultButton)

    const iframe = screen.getByTitle('Space Cats Compilation')
    expect(iframe).toHaveAttribute('src', 'https://www.youtube.com/embed/abc123?autoplay=1')

    await user.click(screen.getByRole('button', { name: 'Back to results' }))

    expect(screen.getByPlaceholderText('Search YouTube…')).toBeInTheDocument()
  })
})
