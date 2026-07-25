import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'
import { PhotoFramePage } from '../../routes/PhotoFramePage'

function renderPage() {
  const router = createMemoryRouter(
    [
      { path: '/photo-frame', element: <PhotoFramePage /> },
      { path: '/', element: <div>Dashboard page</div> },
    ],
    { initialEntries: ['/photo-frame'] },
  )
  return render(<RouterProvider router={router} />)
}

describe('PhotoFramePage', () => {
  it('shows a clearly-labeled demo of the photo frame slideshow', () => {
    renderPage()

    expect(screen.getByRole('heading', { level: 1, name: 'Photo frame' })).toBeInTheDocument()
    expect(screen.getByText('Photo Frame — fullscreen slideshow')).toBeInTheDocument()
    expect(screen.getByText(/no photos are configured yet/)).toBeInTheDocument()
  })

  it('returns to the dashboard via the back link', async () => {
    const user = userEvent.setup()
    renderPage()

    await user.click(screen.getByRole('link', { name: 'Back to Home' }))

    expect(screen.getByText('Dashboard page')).toBeInTheDocument()
  })
})
