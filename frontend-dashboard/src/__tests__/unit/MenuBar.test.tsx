import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { MemoryRouter } from 'react-router'
import { describe, expect, it, vi } from 'vitest'
import { MenuBar } from '../../components/layout/MenuBar'

describe('MenuBar', () => {
  it('renders nothing when closed', () => {
    render(
      <MemoryRouter>
        <MenuBar id="menu" open={false} onClose={() => {}} />
      </MemoryRouter>,
    )

    expect(screen.queryByRole('navigation', { name: 'Primary' })).not.toBeInTheDocument()
  })

  it('renders the nav links when open', () => {
    render(
      <MemoryRouter>
        <MenuBar id="menu" open onClose={() => {}} />
      </MemoryRouter>,
    )

    expect(screen.getByRole('navigation', { name: 'Primary' })).toBeInTheDocument()
    expect(screen.getByRole('link', { name: /home/i })).toHaveAttribute('href', '/')
    expect(screen.getByRole('link', { name: /settings/i })).toBeInTheDocument()
  })

  it('calls onClose when a nav link is clicked', async () => {
    const user = userEvent.setup()
    const onClose = vi.fn()

    render(
      <MemoryRouter>
        <MenuBar id="menu" open onClose={onClose} />
      </MemoryRouter>,
    )

    await user.click(screen.getByRole('link', { name: /home/i }))
    expect(onClose).toHaveBeenCalled()
  })
})
