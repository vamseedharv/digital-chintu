import { BellOff, Check, Trash2 } from 'lucide-react'
import { useNotificationCenterContext } from '../../notifications/useNotificationCenterContext'
import { INTL_TAG } from '../../i18n/translations'
import { useTranslation } from '../../i18n/useTranslation'
import { Heading } from '../ui/Heading'
import { Text } from '../ui/Text'

// The notification bell's dropdown history — rendered by NotificationBell
// only while open. Uses the `floating-surface` utility (index.css,
// 029_Notifications' own design-token extraction) rather than Card/glass
// directly, since this floats above the page like a toast, not in the
// page flow like a dashboard tile.
export function NotificationPanel() {
  const { t, locale } = useTranslation()
  const { historyState, unreadCount, markRead, markAllRead, deleteNotification, clearAll } =
    useNotificationCenterContext()
  const intlTag = INTL_TAG[locale]
  const hasNotifications = historyState.kind === 'success' && historyState.notifications.length > 0

  return (
    <div
      role="dialog"
      aria-label={t('notifications.panel.title')}
      className="floating-surface absolute right-0 top-[46px] flex max-h-[420px] w-[340px] flex-col p-3"
      style={{ zIndex: 'var(--z-dropdown)' }}
    >
      <div className="flex flex-shrink-0 items-center justify-between gap-2 px-1 pb-2">
        <Heading level={3}>{t('notifications.panel.title')}</Heading>
        <div className="flex items-center gap-3">
          {unreadCount > 0 && (
            <button
              type="button"
              onClick={() => markAllRead()}
              className="text-xs font-medium text-brand-600 hover:underline dark:text-brand-400"
            >
              {t('notifications.panel.markAllRead')}
            </button>
          )}
          {hasNotifications && (
            <button
              type="button"
              onClick={() => clearAll()}
              className="text-xs font-medium text-slate-500 hover:underline dark:text-slate-400"
            >
              {t('notifications.panel.clearAll')}
            </button>
          )}
        </div>
      </div>

      <div className="min-h-0 flex-1 overflow-y-auto">
        {historyState.kind === 'loading' && (
          <Text variant="muted" className="px-1">
            {t('notifications.panel.loading')}
          </Text>
        )}
        {historyState.kind === 'error' && (
          <Text variant="muted" className="px-1">
            {t('notifications.panel.loadError')}
          </Text>
        )}
        {historyState.kind === 'success' && historyState.notifications.length === 0 && (
          <div className="flex flex-col items-center gap-2 py-6 text-center">
            <BellOff className="h-5 w-5 text-slate-400" aria-hidden="true" />
            <Text variant="muted">{t('notifications.panel.empty')}</Text>
          </div>
        )}
        {historyState.kind === 'success' && historyState.notifications.length > 0 && (
          <ul className="space-y-1.5">
            {historyState.notifications.map((notification) => (
              <li
                key={notification.id}
                className={`flex items-start gap-2 rounded-xl px-2 py-2 ${
                  notification.read ? '' : 'bg-brand-50 dark:bg-brand-500/10'
                }`}
              >
                <button
                  type="button"
                  onClick={() => {
                    if (!notification.read) markRead(notification.id)
                  }}
                  className="min-w-0 flex-1 text-left"
                >
                  <Text className="truncate font-medium">{notification.title}</Text>
                  {notification.body && (
                    <Text variant="caption" className="line-clamp-2">
                      {notification.body}
                    </Text>
                  )}
                  <Text variant="caption" className="text-slate-400 dark:text-slate-500">
                    {new Date(notification.createdAt).toLocaleString(intlTag, {
                      dateStyle: 'medium',
                      timeStyle: 'short',
                    })}
                  </Text>
                </button>
                <div className="flex shrink-0 flex-col items-center gap-1.5 pt-0.5">
                  {!notification.read && (
                    <button
                      type="button"
                      onClick={() => markRead(notification.id)}
                      aria-label={t('notifications.panel.markRead', { title: notification.title })}
                      className="text-slate-400 hover:text-brand-600 dark:hover:text-brand-400"
                    >
                      <Check className="h-4 w-4" aria-hidden="true" />
                    </button>
                  )}
                  <button
                    type="button"
                    onClick={() => deleteNotification(notification.id)}
                    aria-label={t('notifications.panel.delete', { title: notification.title })}
                    className="text-slate-400 hover:text-red-600 dark:hover:text-red-400"
                  >
                    <Trash2 className="h-4 w-4" aria-hidden="true" />
                  </button>
                </div>
              </li>
            ))}
          </ul>
        )}
      </div>
    </div>
  )
}
