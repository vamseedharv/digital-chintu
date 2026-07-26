import { render, screen, waitFor } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { PhotoFramePage } from '../../routes/PhotoFramePage'

function stubSettings(photoFrameEnabled: boolean) {
  vi.stubGlobal(
    'fetch',
    vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ photo_frame_enabled: photoFrameEnabled }),
    }),
  )
}

describe('PhotoFramePage', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
  })

  it('renders the fullscreen slideshow placeholder when the feature is enabled', async () => {
    stubSettings(true)

    render(
      <MemoryRouter>
        <PhotoFramePage />
      </MemoryRouter>,
    )

    await waitFor(() => {
      expect(screen.getByText(/fullscreen slideshow/i)).toBeInTheDocument()
    })
    expect(screen.getByRole('link', { name: 'Back to dashboard' })).toHaveAttribute('href', '/')
  })

  it('shows a disabled message with a link to Settings when the feature is off', async () => {
    stubSettings(false)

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
