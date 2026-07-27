import { act, render, screen, waitFor } from '@testing-library/react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { PhotoFrameSlideshow } from '../../components/dashboard/PhotoFrameSlideshow'

function stubFetch(options: {
  available: boolean
  slideSeconds?: number
  photos?: { id: string }[]
}) {
  const slideSeconds = options.slideSeconds ?? 8
  const photos = options.photos ?? []

  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      if (url.includes('/api/v1/photos/status')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ available: options.available, slide_seconds: slideSeconds }),
        })
      }
      if (url.includes('/api/v1/photos')) {
        return Promise.resolve({ ok: true, json: async () => ({ photos }) })
      }
      return Promise.resolve({ ok: true, json: async () => ({}) })
    }),
  )
}

describe('PhotoFrameSlideshow', () => {
  beforeEach(() => {
    vi.useFakeTimers({ shouldAdvanceTime: true })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.useRealTimers()
  })

  it('shows the unavailable message when no source is configured', async () => {
    stubFetch({ available: false })

    render(<PhotoFrameSlideshow />)

    await waitFor(() => {
      expect(screen.getByText(/No photos configured yet/)).toBeInTheDocument()
    })
  })

  it('shows an empty message when the source has no photos', async () => {
    stubFetch({ available: true, photos: [] })

    render(<PhotoFrameSlideshow />)

    await waitFor(() => {
      expect(screen.getByText(/No photos found/)).toBeInTheDocument()
    })
  })

  it('renders the first photo once photos are available', async () => {
    stubFetch({ available: true, photos: [{ id: 'first.jpg' }, { id: 'second.jpg' }] })

    render(<PhotoFrameSlideshow />)

    const img = await screen.findByRole('img', { name: 'Photo frame slideshow image' })
    expect(img).toHaveAttribute('src', expect.stringContaining('/api/v1/photos/first.jpg/image'))
  })

  it('advances to the next photo after the configured slide interval', async () => {
    stubFetch({
      available: true,
      slideSeconds: 5,
      photos: [{ id: 'first.jpg' }, { id: 'second.jpg' }],
    })

    render(<PhotoFrameSlideshow />)

    await screen.findByRole('img', { name: 'Photo frame slideshow image' })

    await act(async () => {
      vi.advanceTimersByTime(5000)
    })

    await waitFor(() => {
      expect(screen.getByRole('img', { name: 'Photo frame slideshow image' })).toHaveAttribute(
        'src',
        expect.stringContaining('/api/v1/photos/second.jpg/image'),
      )
    })
  })

  it('loops back to the first photo after the last one', async () => {
    stubFetch({
      available: true,
      slideSeconds: 5,
      photos: [{ id: 'first.jpg' }, { id: 'second.jpg' }],
    })

    render(<PhotoFrameSlideshow />)

    await screen.findByRole('img', { name: 'Photo frame slideshow image' })

    await act(async () => {
      vi.advanceTimersByTime(10000)
    })

    await waitFor(() => {
      expect(screen.getByRole('img', { name: 'Photo frame slideshow image' })).toHaveAttribute(
        'src',
        expect.stringContaining('/api/v1/photos/first.jpg/image'),
      )
    })
  })

  it('shows an error message when the status fetch fails', async () => {
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new Error('network error')))

    render(<PhotoFrameSlideshow />)

    await waitFor(() => {
      expect(screen.getByRole('alert')).toHaveTextContent('Could not load photos.')
    })
  })
})
