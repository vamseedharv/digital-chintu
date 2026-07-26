import { render, screen } from '@testing-library/react'
import { MemoryRouter } from 'react-router'
import { describe, expect, it } from 'vitest'
import { LinkButton } from '../../components/ui/LinkButton'

describe('LinkButton', () => {
  it('renders a real link, not a button, styled like the primary Button', () => {
    render(
      <MemoryRouter>
        <LinkButton to="/">Back to Home</LinkButton>
      </MemoryRouter>,
    )

    const link = screen.getByRole('link', { name: 'Back to Home' })
    expect(link).toHaveAttribute('href', '/')
    // The primary variant's background is a theme-color-driven oklch()
    // value (see buttonStyles.ts), not a static Tailwind class — checking
    // for its distinctive shadow class is a stable enough signal that
    // this is styled as the primary variant.
    expect(link.className).toContain('shadow-[0_0_20px_-6px_oklch(0.55_0.18_var(--theme-h1)/0.6)]')
  })

  it('applies the requested variant', () => {
    render(
      <MemoryRouter>
        <LinkButton to="/" variant="secondary">
          Cancel
        </LinkButton>
      </MemoryRouter>,
    )

    expect(screen.getByRole('link', { name: 'Cancel' })).toHaveClass('border-slate-300')
  })
})
