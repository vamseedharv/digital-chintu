import { useEffect, useRef, useState } from 'react'
import { Menu } from 'lucide-react'
import { NavLink } from 'react-router'
import { useTranslation } from '../../i18n/useTranslation'

// The touch/manual fallback for getting between screens — voice is the
// primary way to navigate this kiosk surface (say "Hey Aria, open
// settings"), so there is no persistent sidebar or top bar (the source
// design has none either; its own "Screens" bar is explicitly commented
// "demo nav, not part of product UI"). This adopts that same idea for real
// product navigation instead: a single small icon button, in the exact
// visual slot/style the design used for its own toggle (38px circle,
// opacity 0.5 → 0.85 on hover), that reveals a minimal link list only when
// asked for — see docs/features (Settings' "Manual input fallback" row:
// "Only shown if voice fails or on emergency").
export function FallbackNav() {
  const { t } = useTranslation()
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

  const links: { to: string; label: string }[] = [
    { to: '/', label: t('nav.home') },
    { to: '/conversation', label: t('nav.conversation') },
    { to: '/settings', label: t('nav.settings') },
    // Deliberately last, same visual weight as the others but the least
    // likely to be clicked by accident — 048_Admin_Panel is an operator
    // surface, not a household-facing one, and this already-collapsed-
    // by-default menu is the most unobtrusive place in the app to put it.
    { to: '/admin', label: t('nav.admin') },
  ]

  return (
    <div ref={containerRef} className="relative z-20 flex-shrink-0">
      <button
        type="button"
        onClick={() => setOpen((current) => !current)}
        title={t('nav.fallbackToggle')}
        aria-label={t('nav.fallbackToggle')}
        aria-expanded={open}
        className="flex h-[38px] w-[38px] items-center justify-center rounded-full opacity-50 transition-opacity hover:opacity-85"
        style={{ background: 'oklch(0.5 0.16 var(--aria-h1) / 0.5)', color: 'var(--aria-text0)' }}
      >
        <Menu className="h-4 w-4" aria-hidden="true" />
      </button>

      {open && (
        <nav
          aria-label={t('nav.primary')}
          className="absolute right-0 top-[46px] flex min-w-[160px] flex-col gap-1 rounded-2xl p-2 backdrop-blur-md"
          style={{
            background: 'var(--aria-header0)',
            border: '1px solid oklch(0.4 0.08 var(--aria-h1) / 0.25)',
          }}
        >
          {links.map((link) => (
            <NavLink
              key={link.to}
              to={link.to}
              end={link.to === '/'}
              onClick={() => setOpen(false)}
              className={({ isActive }) =>
                `rounded-xl px-3 py-2 text-sm font-medium transition-colors ${isActive ? 'opacity-100' : 'opacity-70 hover:opacity-100'}`
              }
              style={{ color: 'var(--aria-text0)' }}
            >
              {link.label}
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  )
}
