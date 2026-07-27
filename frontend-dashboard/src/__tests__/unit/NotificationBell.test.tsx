import { render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { NotificationBell } from '../../components/notifications/NotificationBell'
import { NotificationCenterContext } from '../../notifications/NotificationCenterContext'
import type { NotificationCenterContextValue, NotificationItem } from '../../notifications/NotificationCenterContext'

const NOTIFICATION_A: NotificationItem = {
  id: 1,
  title: 'Buy milk',
  body: '2%',
  source: 'reminder',
  createdAt: '2026-01-01T09:00:00Z',
  readAt: null,
  read: false,
}

function makeContextValue(
  overrides: Partial<NotificationCenterContextValue> = {},
): NotificationCenterContextValue {
  return {
    historyState: { kind: 'success', notifications: [] },
    unreadCount: 0,
    toasts: [],
    markRead: vi.fn(),
    markAllRead: vi.fn(),
    deleteNotification: vi.fn(),
    clearAll: vi.fn(),
    dismissToast: vi.fn(),
    ...overrides,
  }
}

function renderBell(value: NotificationCenterContextValue) {
  function Providers({ children }: { children: ReactNode }) {
    return (
      <NotificationCenterContext.Provider value={value}>{children}</NotificationCenterContext.Provider>
    )
  }
  return render(<NotificationBell />, { wrapper: Providers })
}

describe('NotificationBell', () => {
  it('renders without an unread badge when there is nothing unread', () => {
    renderBell(makeContextValue({ unreadCount: 0 }))

    expect(screen.getByRole('button', { name: 'Notifications' })).toBeInTheDocument()
  })

  it('shows the unread count in the accessible label and as a badge', () => {
    renderBell(makeContextValue({ unreadCount: 3 }))

    expect(screen.getByRole('button', { name: /3 unread/i })).toBeInTheDocument()
    expect(screen.getByText('3')).toBeInTheDocument()
  })

  it('caps the visible badge at "9+" for a large unread count', () => {
    renderBell(makeContextValue({ unreadCount: 42 }))

    expect(screen.getByText('9+')).toBeInTheDocument()
  })

  it('opens the panel on click and closes it again on a second click', async () => {
    const user = userEvent.setup()
    renderBell(makeContextValue())

    await user.click(screen.getByRole('button', { name: 'Notifications' }))
    expect(screen.getByRole('dialog', { name: 'Notifications' })).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'Notifications' }))
    expect(screen.queryByRole('dialog')).not.toBeInTheDocument()
  })

  it('closes the panel on Escape', async () => {
    const user = userEvent.setup()
    renderBell(makeContextValue())

    await user.click(screen.getByRole('button', { name: 'Notifications' }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    await user.keyboard('{Escape}')
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('closes the panel on an outside click', async () => {
    const user = userEvent.setup()
    render(
      <div>
        <NotificationCenterContext.Provider value={makeContextValue()}>
          <NotificationBell />
        </NotificationCenterContext.Provider>
        <button type="button">outside</button>
      </div>,
    )

    await user.click(screen.getByRole('button', { name: 'Notifications' }))
    expect(screen.getByRole('dialog')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: 'outside' }))
    await waitFor(() => expect(screen.queryByRole('dialog')).not.toBeInTheDocument())
  })

  it('renders the history list and wires up per-item actions', async () => {
    const markRead = vi.fn()
    const deleteNotification = vi.fn()
    const user = userEvent.setup()
    renderBell(
      makeContextValue({
        historyState: { kind: 'success', notifications: [NOTIFICATION_A] },
        unreadCount: 1,
        markRead,
        deleteNotification,
      }),
    )

    await user.click(screen.getByRole('button', { name: /1 unread/i }))
    expect(screen.getByText('Buy milk')).toBeInTheDocument()

    await user.click(screen.getByRole('button', { name: "Mark 'Buy milk' as read" }))
    expect(markRead).toHaveBeenCalledWith(1)

    await user.click(screen.getByRole('button', { name: "Delete 'Buy milk'" }))
    expect(deleteNotification).toHaveBeenCalledWith(1)
  })

  it('shows an empty state when there is no history', async () => {
    const user = userEvent.setup()
    renderBell(makeContextValue({ historyState: { kind: 'success', notifications: [] } }))

    await user.click(screen.getByRole('button', { name: 'Notifications' }))

    expect(screen.getByText('No notifications yet.')).toBeInTheDocument()
  })

  it('shows a load-error message when the history fetch failed', async () => {
    const user = userEvent.setup()
    renderBell(makeContextValue({ historyState: { kind: 'error' } }))

    await user.click(screen.getByRole('button', { name: 'Notifications' }))

    expect(screen.getByText('Could not load notifications.')).toBeInTheDocument()
  })

  it('"Mark all read" and "Clear all" call their context actions', async () => {
    const markAllRead = vi.fn()
    const clearAll = vi.fn()
    const user = userEvent.setup()
    renderBell(
      makeContextValue({
        historyState: { kind: 'success', notifications: [NOTIFICATION_A] },
        unreadCount: 1,
        markAllRead,
        clearAll,
      }),
    )

    await user.click(screen.getByRole('button', { name: /1 unread/i }))
    await user.click(screen.getByRole('button', { name: 'Mark all read' }))
    await user.click(screen.getByRole('button', { name: 'Clear all' }))

    expect(markAllRead).toHaveBeenCalledTimes(1)
    expect(clearAll).toHaveBeenCalledTimes(1)
  })
})
