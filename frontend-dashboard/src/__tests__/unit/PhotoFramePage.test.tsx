import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PhotoFramePage } from '../../routes/PhotoFramePage'

function stubFetch(options: {
  photoFrameEnabled: boolean
  photoStatus?: { available: boolean; slide_seconds: number }
  photos?: { photos: { id: string }[] }
}) {
  const photoStatus = options.photoStatus ?? { available: false, slide_seconds: 8 }
  const photos = options.photos ?? { photos: [] }

  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      if (url.includes('/api/v1/photos/status')) {
        return Promise.resolve({ ok: true, json: async () => photoStatus })
      }
      if (url.includes('/api/v1/photos')) {
        return Promise.resolve({ ok: true, json: async () => photos })
      }
      return Promise.resolve({
        ok: true,
        json: async () => ({ photo_frame_enabled: options.photoFrameEnabled }),
      })
    }),
  )
}

describe('PhotoFramePage', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('shows the unavailable hint when no photo source is configured', async () => {
    stubFetch({ photoFrameEnabled: true, photoStatus: { available: false, slide_seconds: 8 } })

    render(
      <MemoryRouter>
        <PhotoFramePage />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByText(/No photos configured yet/)).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Back to dashboard' })).toHaveAttribute('href', '/')
  })

  it('renders a real photo once a source is configured', async () => {
    stubFetch({
      photoFrameEnabled: true,
      photoStatus: { available: true, slide_seconds: 8 },
      photos: { photos: [{ id: 'sunset.jpg' }] },
    })

    render(
      <MemoryRouter>
        <PhotoFramePage />
      </MemoryRouter>,
    )

    const img = await screen.findByRole('img', { name: 'Photo frame slideshow image' })
    expect(img).toHaveAttribute('src', expect.stringContaining('/api/v1/photos/sunset.jpg/image'))
  })

  it('shows a disabled message with a link to Settings when the feature is off', async () => {
    stubFetch({ photoFrameEnabled: false })

    render(
      <MemoryRouter>
        <PhotoFramePage />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByRole('heading', { name: 'Photo Frame is turned off' })).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Go to Settings' })).toHaveAttribute(
      'href',
      '/settings',
    )
  })
})
