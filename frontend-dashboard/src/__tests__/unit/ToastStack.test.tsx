import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import type { ReactNode } from 'react'
import { describe, expect, it, vi } from 'vitest'
import { ToastStack } from '../../components/notifications/ToastStack'
import { NotificationCenterContext } from '../../notifications/NotificationCenterContext'
import type { NotificationCenterContextValue, NotificationItem } from '../../notifications/NotificationCenterContext'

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

function renderStack(value: NotificationCenterContextValue) {
  function Providers({ children }: { children: ReactNode }) {
    return (
      <NotificationCenterContext.Provider value={value}>{children}</NotificationCenterContext.Provider>
    )
  }
  return render(<ToastStack />, { wrapper: Providers })
}

const TOAST_A: NotificationItem = {
  id: 1,
  title: 'Buy milk',
  body: '2%',
  source: 'reminder',
  createdAt: '2026-01-01T09:00:00Z',
  readAt: null,
  read: false,
}

describe('ToastStack', () => {
  it('renders nothing when there are no toasts', () => {
    const { container } = renderStack(makeContextValue({ toasts: [] }))

    expect(container).toBeEmptyDOMElement()
  })

  it('renders one toast per queued notification', () => {
    renderStack(makeContextValue({ toasts: [TOAST_A, { ...TOAST_A, id: 2, title: 'Wake up' }] }))

    expect(screen.getByText('Buy milk')).toBeInTheDocument()
    expect(screen.getByText('Wake up')).toBeInTheDocument()
  })

  it('dismissing a toast calls dismissToast with its id', async () => {
    const dismissToast = vi.fn()
    const user = userEvent.setup()
    renderStack(makeContextValue({ toasts: [TOAST_A], dismissToast }))

    await user.click(screen.getByRole('button', { name: 'Dismiss notification' }))

    expect(dismissToast).toHaveBeenCalledWith(1)
  })
})
