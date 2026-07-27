import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, describe, expect, it, vi } from 'vitest'
import { Toast } from '../../components/notifications/Toast'
import type { NotificationItem } from '../../notifications/NotificationCenterContext'

const NOTIFICATION: NotificationItem = {
  id: 1,
  title: 'Buy milk',
  body: '2%',
  source: 'reminder',
  createdAt: '2026-01-01T09:00:00Z',
  readAt: null,
  read: false,
}

describe('Toast', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('renders the title and body', () => {
    render(<Toast notification={NOTIFICATION} onDismiss={vi.fn()} />)

    expect(screen.getByText('Buy milk')).toBeInTheDocument()
    expect(screen.getByText('2%')).toBeInTheDocument()
  })

  it('omits the body paragraph when there is no body', () => {
    render(<Toast notification={{ ...NOTIFICATION, body: '' }} onDismiss={vi.fn()} />)

    expect(screen.getByText('Buy milk')).toBeInTheDocument()
    expect(screen.queryByText('2%')).not.toBeInTheDocument()
  })

  it('calls onDismiss when the dismiss button is clicked', async () => {
    const onDismiss = vi.fn()
    const user = userEvent.setup()
    render(<Toast notification={NOTIFICATION} onDismiss={onDismiss} />)

    await user.click(screen.getByRole('button', { name: 'Dismiss notification' }))

    expect(onDismiss).toHaveBeenCalledWith(1)
  })

  it('auto-dismisses after the timeout elapses', () => {
    vi.useFakeTimers()
    const onDismiss = vi.fn()
    render(<Toast notification={NOTIFICATION} onDismiss={onDismiss} />)

    vi.advanceTimersByTime(6000)

    expect(onDismiss).toHaveBeenCalledWith(1)
  })

  it('does not auto-dismiss before the timeout elapses', () => {
    vi.useFakeTimers()
    const onDismiss = vi.fn()
    render(<Toast notification={NOTIFICATION} onDismiss={onDismiss} />)

    vi.advanceTimersByTime(5000)

    expect(onDismiss).not.toHaveBeenCalled()
  })
})
