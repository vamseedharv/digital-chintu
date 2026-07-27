import { useEffect } from 'react'
import { X } from 'lucide-react'
import type { NotificationItem } from '../../notifications/NotificationCenterContext'
import { useTranslation } from '../../i18n/useTranslation'
import { Text } from '../ui/Text'

const AUTO_DISMISS_MS = 6000

interface ToastProps {
  notification: NotificationItem
  onDismiss: (id: number) => void
}

export function Toast({ notification, onDismiss }: ToastProps) {
  const { t } = useTranslation()

  useEffect(() => {
    const timer = setTimeout(() => onDismiss(notification.id), AUTO_DISMISS_MS)
    return () => clearTimeout(timer)
  }, [notification.id, onDismiss])

  return (
    <div className="floating-surface pointer-events-auto flex w-[320px] items-start gap-2 p-3">
      <div className="min-w-0 flex-1">
        <Text className="truncate font-medium">{notification.title}</Text>
        {notification.body && (
          <Text variant="caption" className="line-clamp-2">
            {notification.body}
          </Text>
        )}
      </div>
      <button
        type="button"
        onClick={() => onDismiss(notification.id)}
        aria-label={t('notifications.toast.dismiss')}
        className="shrink-0 text-slate-400 hover:text-slate-600 dark:hover:text-slate-200"
      >
        <X className="h-4 w-4" aria-hidden="true" />
      </button>
    </div>
  )
}
