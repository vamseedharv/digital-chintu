import { useEffect, useRef, useState } from 'react'
import { User } from 'lucide-react'
import { useUserAuthContext } from '../../users/useUserAuthContext'
import { useTranslation } from '../../i18n/useTranslation'
import { ProfilePanel } from './ProfilePanel'

// Same toggle-a-small-icon-button-into-a-panel shape as
// components/notifications/NotificationBell.tsx (open state, outside-click
// + Escape to close), placed alongside it and FallbackNav in each
// AppShell-child page's own top-right slot (037_User_Profiles) — this app
// has no shared header/sidebar (see AppShell.tsx's own docstring).
export function ProfileSwitcher() {
  const { t } = useTranslation()
  const { state } = useUserAuthContext()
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

  // No profiles exist yet and nobody's logged in — still shown (it's how
  // the very first profile gets created), just with a generic icon
  // rather than an avatar.
  if (state.kind !== 'ready') return null

  const label = state.user ? state.user.display_name : t('profile.switcher.label')

  return (
    <div ref={containerRef} className="relative z-20 flex-shrink-0">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        title={label}
        aria-label={label}
        aria-expanded={open}
        className="relative flex h-[38px] w-[38px] items-center justify-center rounded-full opacity-50 transition-opacity hover:opacity-85"
        style={
          state.user
            ? { background: state.user.avatar_color, color: '#fff' }
            : { background: 'oklch(0.5 0.16 var(--aria-h1) / 0.5)', color: 'var(--aria-text0)' }
        }
      >
        {state.user ? (
          <span aria-hidden="true" className="text-sm font-semibold">
            {state.user.display_name.slice(0, 1).toUpperCase()}
          </span>
        ) : (
          <User className="h-4 w-4" aria-hidden="true" />
        )}
      </button>

      {open && <ProfilePanel />}
    </div>
  )
}
