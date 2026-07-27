import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import {
  NOTIFICATIONS_WS_URL,
  clearAllNotifications,
  deleteNotification as deleteNotificationRequest,
  fetchNotifications,
  markAllNotificationsRead,
  markNotificationRead,
} from '../api/notifications'
import type { NotificationPushMessage, NotificationResponse } from '../api/notifications'
import { NotificationCenterContext } from './NotificationCenterContext'
import type { NotificationHistoryState, NotificationItem } from './NotificationCenterContext'

const RECONNECT_DELAY_MS = 3000
// Bounds the toast queue during a burst of several notifications arriving
// close together — a user only ever sees the most recent few at once
// regardless, and every notification is still in the history panel
// either way, so there's nothing lost by capping this.
const TOAST_QUEUE_LIMIT = 5

function toItem(data: NotificationResponse): NotificationItem {
  return {
    id: data.id,
    title: data.title,
    body: data.body,
    source: data.source,
    createdAt: data.created_at,
    readAt: data.read_at,
    read: data.read,
  }
}

// Mounted once at the app root (see main.tsx), alongside
// MediaControllerProvider — the single WebSocket connection and the
// notification history it maintains are shared app-wide state (the bell
// in the header and any per-page toast stack both read the same
// unreadCount/toasts), not something each consumer should open its own
// connection for.
export function NotificationCenterProvider({ children }: { children: ReactNode }) {
  const [historyState, setHistoryState] = useState<NotificationHistoryState>({ kind: 'loading' })
  const [toasts, setToasts] = useState<NotificationItem[]>([])

  useEffect(() => {
    let cancelled = false
    fetchNotifications()
      .then((data) => {
        if (cancelled) return
        setHistoryState({ kind: 'success', notifications: data.notifications.map(toItem) })
      })
      .catch(() => {
        if (!cancelled) setHistoryState({ kind: 'error' })
      })
    return () => {
      cancelled = true
    }
  }, [])

  useEffect(() => {
    let cancelled = false
    let socket: WebSocket | null = null
    let reconnectTimer: ReturnType<typeof setTimeout> | undefined

    function connect() {
      if (cancelled) return
      socket = new WebSocket(NOTIFICATIONS_WS_URL)

      socket.onmessage = (event) => {
        if (cancelled) return
        try {
          const message = JSON.parse(event.data as string) as NotificationPushMessage
          if (message.type !== 'notification') return
          const item = toItem(message)
          setHistoryState((prev) =>
            prev.kind === 'success'
              ? { kind: 'success', notifications: [item, ...prev.notifications] }
              : { kind: 'success', notifications: [item] },
          )
          setToasts((prev) => [...prev, item].slice(-TOAST_QUEUE_LIMIT))
        } catch {
          // Malformed frame — ignore rather than crash the UI.
        }
      }
      socket.onclose = () => {
        if (cancelled) return
        reconnectTimer = setTimeout(connect, RECONNECT_DELAY_MS)
      }
      socket.onerror = () => {
        socket?.close()
      }
    }

    connect()

    return () => {
      cancelled = true
      if (reconnectTimer) clearTimeout(reconnectTimer)
      socket?.close()
    }
  }, [])

  const unreadCount = useMemo(
    () =>
      historyState.kind === 'success'
        ? historyState.notifications.filter((n) => !n.read).length
        : 0,
    [historyState],
  )

  const markRead = useCallback((id: number) => {
    markNotificationRead(id, true)
      .then((updated) => {
        const item = toItem(updated)
        setHistoryState((prev) =>
          prev.kind === 'success'
            ? {
                kind: 'success',
                notifications: prev.notifications.map((n) => (n.id === id ? item : n)),
              }
            : prev,
        )
      })
      .catch(() => {
        // Fire-and-forget: a transient failure leaves the item as-is
        // until the next successful fetch/push, same posture
        // useNowPlaying.ts's own playback controls already take.
      })
  }, [])

  const markAllRead = useCallback(() => {
    markAllNotificationsRead()
      .then(() => {
        setHistoryState((prev) =>
          prev.kind === 'success'
            ? {
                kind: 'success',
                notifications: prev.notifications.map((n) => ({
                  ...n,
                  read: true,
                  readAt: n.readAt ?? new Date().toISOString(),
                })),
              }
            : prev,
        )
      })
      .catch(() => {})
  }, [])

  const deleteNotification = useCallback((id: number) => {
    deleteNotificationRequest(id)
      .then(() => {
        setHistoryState((prev) =>
          prev.kind === 'success'
            ? { kind: 'success', notifications: prev.notifications.filter((n) => n.id !== id) }
            : prev,
        )
      })
      .catch(() => {})
  }, [])

  const clearAll = useCallback(() => {
    clearAllNotifications()
      .then(() => setHistoryState({ kind: 'success', notifications: [] }))
      .catch(() => {})
  }, [])

  const dismissToast = useCallback((id: number) => {
    setToasts((prev) => prev.filter((t) => t.id !== id))
  }, [])

  const value = useMemo(
    () => ({
      historyState,
      unreadCount,
      toasts,
      markRead,
      markAllRead,
      deleteNotification,
      clearAll,
      dismissToast,
    }),
    [historyState, unreadCount, toasts, markRead, markAllRead, deleteNotification, clearAll, dismissToast],
  )

  return (
    <NotificationCenterContext.Provider value={value}>{children}</NotificationCenterContext.Provider>
  )
}
