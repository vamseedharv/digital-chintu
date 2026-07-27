import { useContext } from 'react'
import { NotificationCenterContext } from './NotificationCenterContext'

export function useNotificationCenterContext() {
  const context = useContext(NotificationCenterContext)
  if (!context) {
    throw new Error('useNotificationCenterContext must be used within a NotificationCenterProvider')
  }
  return context
}
