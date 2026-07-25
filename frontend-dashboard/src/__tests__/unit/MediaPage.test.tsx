import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'
import { MediaPage } from '../../routes/MediaPage'

function renderPage() {
  const router = createMemoryRouter(
    [
      { path: '/media', element: <MediaPage /> },
      { path: '/', element: <div>Dashboard page</div> },
    ],
    { initialEntries: ['/media'] },
  )
  return render(<RouterProvider router={router} />)
}

describe('MediaPage', () => {
  it('shows a clearly-labeled demo of the media player', () => {
    renderPage()

    expect(screen.getByRole('heading', { level: 1, name: 'Media player' })).toBeInTheDocument()
    expect(screen.getByText('YouTube / media player — embedded video surface')).toBeInTheDocument()
    expect(screen.getByText(/playback isn't wired up yet/)).toBeInTheDocument()
  })

  it('returns to the dashboard via the back link', async () => {
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('link', { name: 'Back to Home' }))

    expect(screen.getByText('Dashboard page')).toBeInTheDocument()
  })
})
