import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { describe, expect, it, vi } from 'vitest'
import { DashboardLayoutSection } from '../../components/dashboard/DashboardLayoutSection'
import type { DashboardLayoutItem } from '../../api/settings'

const LAYOUT: DashboardLayoutItem[] = [
  { id: 'health', visible: true },
  { id: 'weather', visible: false },
  { id: 'reminders', visible: true },
]

describe('DashboardLayoutSection', () => {
  it('renders every widget using its own i18n title, in order', () => {
    render(<DashboardLayoutSection value={LAYOUT} onChange={vi.fn()} />)

    const list = screen.getByRole('list', { name: 'Dashboard layout' })
    const items = list.querySelectorAll('li')
    expect(items).toHaveLength(3)
    expect(items[0]).toHaveTextContent('Backend connection')
    expect(items[1]).toHaveTextContent('Weather')
    expect(items[2]).toHaveTextContent('Reminders')
  })

  it('shows an "Eye" affordance for a visible widget and "EyeOff" for a hidden one', () => {
    render(<DashboardLayoutSection value={LAYOUT} onChange={vi.fn()} />)

    expect(screen.getByRole('button', { name: 'Hide Backend connection' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Show Weather' })).toBeInTheDocument()
    expect(
      screen.getByRole('button', { name: 'Hide Backend connection' }),
    ).toHaveAttribute('aria-pressed', 'true')
    expect(screen.getByRole('button', { name: 'Show Weather' })).toHaveAttribute(
      'aria-pressed',
      'false',
    )
  })

  it('toggling visibility calls onChange with only that widget flipped', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<DashboardLayoutSection value={LAYOUT} onChange={onChange} />)

    await user.click(screen.getByRole('button', { name: 'Show Weather' }))

    expect(onChange).toHaveBeenCalledWith([
      { id: 'health', visible: true },
      { id: 'weather', visible: true },
      { id: 'reminders', visible: true },
    ])
  })

  it('toggling one widget does not affect the others', async () => {
    const onChange = vi.fn()
    const user = userEvent.setup()
    render(<DashboardLayoutSection value={LAYOUT} onChange={onChange} />)

    await user.click(screen.getByRole('button', { name: 'Hide Backend connection' }))

    const [next] = onChange.mock.calls[0] as [DashboardLayoutItem[]]
    expect(next.find((item) => item.id === 'weather')).toEqual({ id: 'weather', visible: false })
    expect(next.find((item) => item.id === 'reminders')).toEqual({
      id: 'reminders',
      visible: true,
    })
  })

  it('each row exposes a drag handle labeled with the widget title', () => {
    render(<DashboardLayoutSection value={LAYOUT} onChange={vi.fn()} />)

    expect(screen.getByRole('button', { name: 'Reorder Backend connection' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reorder Weather' })).toBeInTheDocument()
    expect(screen.getByRole('button', { name: 'Reorder Reminders' })).toBeInTheDocument()
  })

  it('falls back to the raw id for an unrecognized widget rather than crashing', () => {
    render(
      <DashboardLayoutSection
        value={[{ id: 'not-a-real-widget', visible: true }]}
        onChange={vi.fn()}
      />,
    )

    expect(screen.getByText('not-a-real-widget')).toBeInTheDocument()
  })
})
