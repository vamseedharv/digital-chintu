import { useNotificationCenterContext } from '../../notifications/useNotificationCenterContext'
import { useTranslation } from '../../i18n/useTranslation'
import { Toast } from './Toast'

// Mounted once in AppShell.tsx (fixed-position, above every AppShell-child
// route) rather than per-page like NotificationBell — a toast is
// app-wide, ephemeral feedback that can arrive regardless of which page
// the user is looking at, unlike the bell's own history panel, which is a
// deliberate per-page affordance (see NotificationBell.tsx's own
// docstring for why that one *is* duplicated per page).
export function ToastStack() {
  const { t } = useTranslation()
  const { toasts, dismissToast } = useNotificationCenterContext()

  if (toasts.length === 0) return null

  return (
    <div
      role="status"
      aria-label={t('notifications.toast.regionLabel')}
      className="pointer-events-none fixed bottom-5 right-5 flex flex-col-reverse gap-2"
      style={{ zIndex: 'var(--z-toast)' }}
    >
      {toasts.map((toast) => (
        <Toast key={toast.id} notification={toast} onDismiss={dismissToast} />
      ))}
    </div>
  )
}
