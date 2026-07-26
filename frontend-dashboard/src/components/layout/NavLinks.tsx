import clsx from 'clsx'
import { NavLink } from 'react-router'
import { navItems } from '../../app/navigation'
import { useTranslation } from '../../i18n/useTranslation'

export interface NavLinksProps {
  /** Called after navigating — e.g. MobileNav closes itself on link click. */
  onNavigate?: () => void
}

/** The actual pill buttons rendered inside MenuBar's toggle-revealed bar —
 * split out from it so the link list itself doesn't need to know about
 * open/close state, just an optional onNavigate callback.
 *
 * Styled as glass pill buttons — a direct match for the reference design's
 * own "Screens" switcher (`border-radius:999px`, translucent card
 * background, glowing border), not a plain rectangular list row. */
export function NavLinks({ onNavigate }: NavLinksProps) {
  const { t } = useTranslation()

  return (
    <>
      {navItems.map((item) => (
        <NavLink
          key={item.path}
          to={item.path}
          end={item.path === '/'}
          onClick={onNavigate}
          className={({ isActive }) =>
            clsx(
              'glass flex items-center gap-3 rounded-full px-4 py-2.5 text-sm font-semibold transition-all',
              'focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500',
              isActive
                ? 'theme-accent-1-border theme-accent-1-bg theme-accent-1-text theme-accent-1-glow'
                : 'text-slate-700 hover:border-brand-400/30 hover:bg-white/80 dark:text-slate-300 dark:hover:border-brand-400/30 dark:hover:bg-slate-800/70',
            )
          }
        >
          {({ isActive }) => (
            <>
              <item.icon
                aria-hidden="true"
                className={clsx(
                  'h-4 w-4 shrink-0',
                  isActive ? 'theme-accent-1-text' : 'text-slate-500 dark:text-slate-400',
                )}
              />
              {t(item.labelKey)}
            </>
          )}
        </NavLink>
      ))}
    </>
  )
}
