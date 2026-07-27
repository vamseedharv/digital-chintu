import { act, renderHook, waitFor } from '@testing-library/react'
import type { ReactNode } from 'react'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { NotificationCenterProvider } from '../../notifications/NotificationCenterProvider'
import { useNotificationCenterContext } from '../../notifications/useNotificationCenterContext'
import * as notificationsApi from '../../api/notifications'

class FakeWebSocket {
  static instances: FakeWebSocket[] = []
  url: string
  onopen: (() => void) | null = null
  onclose: (() => void) | null = null
  onerror: (() => void) | null = null
  onmessage: ((event: { data: string }) => void) | null = null
  closed = false

  constructor(url: string) {
    this.url = url
    FakeWebSocket.instances.push(this)
  }

  send(): void {}

  close(): void {
    this.closed = true
    this.onclose?.()
  }

  triggerMessage(data: unknown): void {
    this.onmessage?.({ data: JSON.stringify(data) })
  }
}

function latestSocket(): FakeWebSocket {
  const socket = FakeWebSocket.instances.at(-1)
  if (!socket) throw new Error('no FakeWebSocket instance was created')
  return socket
}

vi.mock('../../api/notifications', async (importOriginal) => {
  const actual = await importOriginal<typeof import('../../api/notifications')>()
  return {
    ...actual,
    fetchNotifications: vi.fn(),
    markNotificationRead: vi.fn(),
    markAllNotificationsRead: vi.fn(),
    deleteNotification: vi.fn(),
    clearAllNotifications: vi.fn(),
  }
})

const NOTIFICATION_A = {
  id: 1,
  title: 'Buy milk',
  body: '2%',
  source: 'reminder',
  created_at: '2026-01-01T09:00:00Z',
  read_at: null,
  read: false,
}

function wrapper({ children }: { children: ReactNode }) {
  return <NotificationCenterProvider>{children}</NotificationCenterProvider>
}

describe('NotificationCenterProvider', () => {
  beforeEach(() => {
    FakeWebSocket.instances = []
    vi.stubGlobal('WebSocket', FakeWebSocket)
    vi.mocked(notificationsApi.fetchNotifications).mockResolvedValue({
      notifications: [],
      unread_count: 0,
    })
  })

  afterEach(() => {
    vi.unstubAllGlobals()
    vi.clearAllMocks()
  })

  it('starts in a loading state, then reflects the fetched history', async () => {
    vi.mocked(notificationsApi.fetchNotifications).mockResolvedValue({
      notifications: [NOTIFICATION_A],
      unread_count: 1,
    })

    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })

    expect(result.current.historyState).toEqual({ kind: 'loading' })

    await waitFor(() => {
      expect(result.current.historyState.kind).toBe('success')
    })
    expect(result.current.unreadCount).toBe(1)
  })

  it('falls back to an error state when the initial fetch fails', async () => {
    vi.mocked(notificationsApi.fetchNotifications).mockRejectedValue(new Error('503'))

    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })

    await waitFor(() => {
      expect(result.current.historyState).toEqual({ kind: 'error' })
    })
  })

  it('a pushed notification is prepended to history and queued as a toast', async () => {
    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })
    await waitFor(() => expect(result.current.historyState.kind).toBe('success'))

    act(() => {
      latestSocket().triggerMessage({ type: 'notification', ...NOTIFICATION_A })
    })

    expect(result.current.unreadCount).toBe(1)
    expect(result.current.toasts).toHaveLength(1)
    expect(result.current.toasts[0]?.title).toBe('Buy milk')
    if (result.current.historyState.kind === 'success') {
      expect(result.current.historyState.notifications[0]?.title).toBe('Buy milk')
    }
  })

  it('ignores a malformed WebSocket frame instead of crashing', async () => {
    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })
    await waitFor(() => expect(result.current.historyState.kind).toBe('success'))

    act(() => {
      latestSocket().onmessage?.({ data: 'not json' })
    })

    expect(result.current.unreadCount).toBe(0)
  })

  it('dismissToast removes only the targeted toast', async () => {
    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })
    await waitFor(() => expect(result.current.historyState.kind).toBe('success'))

    act(() => {
      latestSocket().triggerMessage({ type: 'notification', ...NOTIFICATION_A })
      latestSocket().triggerMessage({ type: 'notification', ...NOTIFICATION_A, id: 2 })
    })
    expect(result.current.toasts).toHaveLength(2)

    act(() => {
      result.current.dismissToast(1)
    })

    expect(result.current.toasts.map((t) => t.id)).toEqual([2])
  })

  it('markRead updates the matching item from the API response', async () => {
    vi.mocked(notificationsApi.fetchNotifications).mockResolvedValue({
      notifications: [NOTIFICATION_A],
      unread_count: 1,
    })
    vi.mocked(notificationsApi.markNotificationRead).mockResolvedValue({
      ...NOTIFICATION_A,
      read: true,
      read_at: '2026-01-01T09:05:00Z',
    })

    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })
    await waitFor(() => expect(result.current.historyState.kind).toBe('success'))

    act(() => {
      result.current.markRead(1)
    })

    await waitFor(() => expect(result.current.unreadCount).toBe(0))
    expect(notificationsApi.markNotificationRead).toHaveBeenCalledWith(1, true)
  })

  it('markAllRead marks every notification read locally after the API call', async () => {
    vi.mocked(notificationsApi.fetchNotifications).mockResolvedValue({
      notifications: [NOTIFICATION_A, { ...NOTIFICATION_A, id: 2 }],
      unread_count: 2,
    })
    vi.mocked(notificationsApi.markAllNotificationsRead).mockResolvedValue(undefined)

    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })
    await waitFor(() => expect(result.current.unreadCount).toBe(2))

    act(() => {
      result.current.markAllRead()
    })

    await waitFor(() => expect(result.current.unreadCount).toBe(0))
  })

  it('deleteNotification removes the item locally after the API call', async () => {
    vi.mocked(notificationsApi.fetchNotifications).mockResolvedValue({
      notifications: [NOTIFICATION_A],
      unread_count: 1,
    })
    vi.mocked(notificationsApi.deleteNotification).mockResolvedValue(undefined)

    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })
    await waitFor(() => expect(result.current.unreadCount).toBe(1))

    act(() => {
      result.current.deleteNotification(1)
    })

    await waitFor(() => {
      expect(
        result.current.historyState.kind === 'success' && result.current.historyState.notifications,
      ).toEqual([])
    })
  })

  it('clearAll empties history locally after the API call', async () => {
    vi.mocked(notificationsApi.fetchNotifications).mockResolvedValue({
      notifications: [NOTIFICATION_A],
      unread_count: 1,
    })
    vi.mocked(notificationsApi.clearAllNotifications).mockResolvedValue(undefined)

    const { result } = renderHook(() => useNotificationCenterContext(), { wrapper })
    await waitFor(() => expect(result.current.unreadCount).toBe(1))

    act(() => {
      result.current.clearAll()
    })

    await waitFor(() => {
      expect(
        result.current.historyState.kind === 'success' && result.current.historyState.notifications,
      ).toEqual([])
    })
  })

  it('reconnects the socket after it closes', () => {
    vi.useFakeTimers()
    try {
      renderHook(() => useNotificationCenterContext(), { wrapper })
      expect(FakeWebSocket.instances).toHaveLength(1)

      act(() => {
        latestSocket().close()
      })
      act(() => {
        vi.advanceTimersByTime(3000)
      })

      expect(FakeWebSocket.instances).toHaveLength(2)
    } finally {
      vi.useRealTimers()
    }
  })

  it('closes the socket and stops reconnecting on unmount', () => {
    vi.useFakeTimers()
    try {
      const { unmount } = renderHook(() => useNotificationCenterContext(), { wrapper })
      const socket = latestSocket()

      unmount()

      expect(socket.closed).toBe(true)

      act(() => {
        vi.advanceTimersByTime(5000)
      })
      expect(FakeWebSocket.instances).toHaveLength(1)
    } finally {
      vi.useRealTimers()
    }
  })
})
