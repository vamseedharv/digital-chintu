import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { MediaPage } from '../../routes/MediaPage'

describe('MediaPage', () => {
  it('renders the placeholder media surface and a link back to the dashboard', () => {
    render(
      <MemoryRouter>
        <MediaPage />
      </MemoryRouter>,
    )

    expect(screen.getByText(/embedded video\/audio surface/i)).toBeInTheDocument()
    expect(screen.getByRole('link', { name: 'Back to dashboard' })).toHaveAttribute('href', '/')
  })
})
