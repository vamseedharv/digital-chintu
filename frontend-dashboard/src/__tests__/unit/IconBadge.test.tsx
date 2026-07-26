import { render } from '@testing-library/react'
import { Clock } from 'lucide-react'
import { describe, expect, it } from 'vitest'
import { IconBadge } from '../../components/ui/IconBadge'

describe('IconBadge', () => {
  it('renders the icon decoratively (icon carries no independent accessible name)', () => {
    const { container } = render(<IconBadge icon={Clock} />)
    const icon = container.querySelector('svg')

    expect(icon).toHaveAttribute('aria-hidden', 'true')
  })

  it('applies a different accent class for cyan vs the violet default', () => {
    const { container: violet } = render(<IconBadge icon={Clock} />)
    const { container: cyan } = render(<IconBadge icon={Clock} accent="cyan" />)

    expect(violet.querySelector('span')?.className).toContain('theme-accent-1-border')
    expect(cyan.querySelector('span')?.className).toContain('theme-accent-2-border')
  })
})
