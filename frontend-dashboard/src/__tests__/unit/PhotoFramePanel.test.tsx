import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PhotoFramePanel } from '../../components/dashboard/PhotoFramePanel'

function stubFetch(options: { available: boolean; photos?: { id: string }[] }) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockImplementation((url: string) => {
      if (url.includes('/api/v1/photos/status')) {
        return Promise.resolve({
          ok: true,
          json: async () => ({ available: options.available, slide_seconds: 8 }),
        })
      }
      if (url.includes('/api/v1/photos')) {
        return Promise.resolve({ ok: true, json: async () => ({ photos: options.photos ?? [] }) })
      }
      return Promise.resolve({ ok: true, json: async () => ({}) })
    }),
  )
}

describe('PhotoFramePanel', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('has an expand link to the fullscreen slideshow', async () => {
    stubFetch({ available: false })

    render(
      <MemoryRouter>
        <PhotoFramePanel />
      </MemoryRouter>,
    )

    expect(screen.getByRole('link', { name: 'Expand photo frame' })).toHaveAttribute(
      'href',
      '/photo-frame',
    )
  })

  it('has an accessible heading even though the caption is visually hidden', async () => {
    stubFetch({ available: false })

    render(
      <MemoryRouter>
        <PhotoFramePanel />
      </MemoryRouter>,
    )

    expect(screen.getByRole('heading', { level: 2, name: 'Photo Frame' })).toBeInTheDocument()
  })

  it('renders a real photo once a source is configured', async () => {
    stubFetch({ available: true, photos: [{ id: 'sunset.jpg' }] })

    render(
      <MemoryRouter>
        <PhotoFramePanel />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByRole('img', { name: 'Photo frame slideshow image' })).toHaveAttribute(
        'src',
        expect.stringContaining('/api/v1/photos/sunset.jpg/image'),
      )
    })
  })
})
