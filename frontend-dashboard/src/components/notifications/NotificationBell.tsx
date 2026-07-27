import { useEffect, useRef, useState } from 'react'
import { Bell } from 'lucide-react'
import { useNotificationCenterContext } from '../../notifications/useNotificationCenterContext'
import { useTranslation } from '../../i18n/useTranslation'
import { NotificationPanel } from './NotificationPanel'

// Same toggle-a-small-icon-button-into-a-panel shape as
// components/voice/FallbackNav.tsx (open state, outside-click + Escape to
// close) — placed alongside FallbackNav on every AppShell-child page
// (Dashboard/Conversation/Settings), not inside AppShell itself: this app
// has no shared header/sidebar (see AppShell.tsx's own docstring), so
// each page already places FallbackNav in its own top-right slot, and
// this joins it there rather than inventing a different pattern.
export function NotificationBell() {
  const { t } = useTranslation()
  const { unreadCount } = useNotificationCenterContext()
  const [open, setOpen] = useState(false)
  const containerRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    if (!open) return

    function handlePointerDown(event: MouseEvent) {
      if (containerRef.current && !containerRef.current.contains(event.target as Node)) {
        setOpen(false)
      }
    }
    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') setOpen(false)
    }

    document.addEventListener('mousedown', handlePointerDown)
    document.addEventListener('keydown', handleKeyDown)
    return () => {
      document.removeEventListener('mousedown', handlePointerDown)
      document.removeEventListener('keydown', handleKeyDown)
    }
  }, [open])

  const label =
    unreadCount > 0
      ? t('notifications.bell.labelWithUnread', { count: unreadCount })
      : t('notifications.bell.label')

  return (
    <div ref={containerRef} className="relative z-20 flex-shrink-0">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        title={label}
        aria-label={label}
        aria-expanded={open}
        className="relative flex h-[38px] w-[38px] items-center justify-center rounded-full opacity-50 transition-opacity hover:opacity-85"
        style={{ background: 'oklch(0.5 0.16 var(--aria-h1) / 0.5)', color: 'var(--aria-text0)' }}
      >
        <Bell className="h-4 w-4" aria-hidden="true" />
        {unreadCount > 0 && (
          <span
            aria-hidden="true"
            className="absolute -right-0.5 -top-0.5 flex h-4 min-w-[16px] items-center justify-center rounded-full px-1 text-[10px] font-semibold text-white"
            style={{ background: 'oklch(0.6 0.2 25)' }}
          >
            {unreadCount > 9 ? '9+' : unreadCount}
          </span>
        )}
      </button>

      {open && <NotificationPanel />}
    </div>
  )
}
