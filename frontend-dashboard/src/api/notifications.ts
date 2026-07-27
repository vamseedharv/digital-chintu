import { apiDelete, apiGet, apiPatch, apiPostNoContent, API_WS_BASE_URL } from './client'

export const NOTIFICATIONS_WS_URL = `${API_WS_BASE_URL}/api/v1/ws/notifications`

export interface NotificationResponse {
  id: number
  title: string
  body: string
  source: string
  created_at: string
  read_at: string | null
  read: boolean
}

export interface NotificationListResponse {
  notifications: NotificationResponse[]
  unread_count: number
}

// The shape pushed over /ws/notifications for each newly recorded
// notification — same fields as NotificationResponse, plus the `type`
// discriminator every message on this app's WebSockets carries (see
// api/conversation.ts's own ConversationServerMessage).
export interface NotificationPushMessage extends NotificationResponse {
  type: 'notification'
}

export function fetchNotifications(): Promise<NotificationListResponse> {
  return apiGet<NotificationListResponse>('/api/v1/notifications')
}

export function markNotificationRead(id: number, read = true): Promise<NotificationResponse> {
  return apiPatch<NotificationResponse>(`/api/v1/notifications/${id}`, { read })
}

export function markAllNotificationsRead(): Promise<void> {
  return apiPostNoContent('/api/v1/notifications/read-all')
}

export function deleteNotification(id: number): Promise<void> {
  return apiDelete(`/api/v1/notifications/${id}`)
}

export function clearAllNotifications(): Promise<void> {
  return apiDelete('/api/v1/notifications')
}
