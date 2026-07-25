import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'
import { PhotoFramePanel } from '../../components/dashboard/PhotoFramePanel'

function renderWithRouter() {
  const router = createMemoryRouter([
    { path: '/', element: <PhotoFramePanel /> },
    { path: '/photo-frame', element: <div>Photo frame page</div> },
  ])
  return render(<RouterProvider router={router} />)
}

describe('PhotoFramePanel', () => {
  it('shows illustrative content clearly labeled as a demo preview', () => {
    renderWithRouter()

    expect(screen.getByText('Photo Frame — rotating memories')).toBeInTheDocument()
    expect(screen.getByText('Demo preview')).toBeInTheDocument()
  })

  it('opens the photo frame demo screen when expanded', async () => {
    const user = userEvent.setup()
    renderWithRouter()

    await user.click(screen.getByRole('button', { name: 'Expand fullscreen' }))

    expect(screen.getByText('Photo frame page')).toBeInTheDocument()
  })
})
