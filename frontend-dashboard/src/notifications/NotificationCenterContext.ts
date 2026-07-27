import { createContext } from 'react'

// The notification-center's own normalized shape — a thin camelCase
// wrapper over api/notifications.ts's NotificationResponse (same
// "backend response vs. UI-facing shape" split 028_Media_Controller's
// NowPlayingInfo already established for itself).
export interface NotificationItem {
  id: number
  title: string
  body: string
  source: string
  createdAt: string
  readAt: string | null
  read: boolean
}

// fetch-once-on-mount, same convention every other useXState hook in this
// app follows (see useNowPlaying.ts/useHealth.ts) — 'error' means the
// initial history fetch failed; the live WebSocket connection (toasts,
// unread count) still works independently of history ever loading.
export type NotificationHistoryState =
  | { kind: 'loading' }
  | { kind: 'success'; notifications: NotificationItem[] }
  | { kind: 'error' }

export interface NotificationCenterContextValue {
  historyState: NotificationHistoryState
  unreadCount: number
  // Newly-arrived notifications not yet shown-and-dismissed as a toast —
  // ToastStack renders these and calls dismissToast once each has had
  // its moment, independent of the notification's own read/unread state
  // (dismissing a toast is not the same as marking it read).
  toasts: NotificationItem[]
  markRead: (id: number) => void
  markAllRead: () => void
  deleteNotification: (id: number) => void
  clearAll: () => void
  dismissToast: (id: number) => void
}

export const NotificationCenterContext = createContext<NotificationCenterContextValue | undefined>(
  undefined,
)
