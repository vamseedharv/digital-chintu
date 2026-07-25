import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { createMemoryRouter, RouterProvider } from 'react-router'
import { describe, expect, it } from 'vitest'
import { NowPlayingWidget } from '../../components/dashboard/NowPlayingWidget'

function renderWithRouter() {
  const router = createMemoryRouter([
    { path: '/', element: <NowPlayingWidget /> },
    { path: '/media', element: <div>Media page</div> },
  ])
  return render(<RouterProvider router={router} />)
}

describe('NowPlayingWidget', () => {
  it('shows illustrative content clearly labeled as a demo preview', () => {
    renderWithRouter()

    expect(screen.getByRole('heading', { level: 2, name: 'Now Playing' })).toBeInTheDocument()
    expect(screen.getByText('Weightless')).toBeInTheDocument()
    expect(screen.getByText('Marconi Union · Paused')).toBeInTheDocument()
    expect(screen.getByText('Demo preview')).toBeInTheDocument()
  })

  it('opens the media demo screen when "Open player" is clicked', async () => {
    const user = userEvent.setup()
    renderWithRouter()

    await user.click(screen.getByRole('button', { name: 'Open player' }))

    expect(screen.getByText('Media page')).toBeInTheDocument()
  })
})
