import { useEffect, useId, useRef, useState } from 'react'
import { Outlet, useNavigate } from 'react-router'
import { Sparkles } from 'lucide-react'
import clsx from 'clsx'
import { useHealth } from '../api/useHealth'
import type { HealthState } from '../api/useHealth'
import { useSettings } from '../api/useSettings'
import { useTranslation } from '../i18n/useTranslation'
import { ThemeToggle } from '../components/ThemeToggle'
import { MenuBar } from '../components/layout/MenuBar'
import { PageContainer } from '../components/layout/PageContainer'

const DEFAULT_APP_NAME = 'Digital Chintu'

export interface AppShellContext {
  health: HealthState
  appName: string
}

export function AppShell() {
  const { t } = useTranslation()
  const health = useHealth()
  const { state: settingsState } = useSettings()
  const appName = health.kind === 'success' ? health.data.app_name : DEFAULT_APP_NAME
  const [menuOpen, setMenuOpen] = useState(false)
  const toggleButtonRef = useRef<HTMLButtonElement>(null)
  const menuBarId = useId()
  const navigate = useNavigate()

  useEffect(() => {
    document.title = appName
  }, [appName])

  useEffect(() => {
    // AppShell only ever renders for routes other than /onboarding (see
    // router.tsx — onboarding is a sibling route, not a child of this
    // layout), so any incomplete-onboarding user reaching any of them
    // should be sent there. Only acts once the fetch actually resolves —
    // never redirects while loading (avoids a flash) or on a fetch error
    // (can't know onboarding status, so don't guess).
    if (settingsState.kind === 'success' && !settingsState.data.onboarding_complete) {
      navigate('/onboarding', { replace: true })
    }
  }, [settingsState, navigate])

  useEffect(() => {
    if (!menuOpen) return

    function handleKeyDown(event: KeyboardEvent) {
      if (event.key === 'Escape') {
        setMenuOpen(false)
        toggleButtonRef.current?.focus()
      }
    }

    document.addEventListener('keydown', handleKeyDown)
    return () => document.removeEventListener('keydown', handleKeyDown)
  }, [menuOpen])

  return (
    // A fixed-height app shell (not a normally-flowing page) — the header
    // stays put, and PageContainer below is the single scrollable region,
    // so a dashboard with more tiles than fit the viewport scrolls its own
    // content instead of dragging the header out of view with it.
    <div className="flex h-screen flex-col overflow-hidden">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:shadow-lg dark:focus:bg-slate-800"
      >
        {t('appShell.skipToContent')}
      </a>

      <header className="flex shrink-0 items-center justify-between gap-3 px-6 py-4">
        <span data-testid="app-name" className="text-lg font-semibold">
          {appName}
        </span>
        <div className="flex items-center gap-3">
          <ThemeToggle />
          {/* The reference design's own "✨" toggle — reveals the menu bar
              below rather than a persistent sidebar, matching its
              `toggleNav`/`showNav` behavior exactly, closed by default on
              every screen size. */}
          <button
            ref={toggleButtonRef}
            type="button"
            onClick={() => setMenuOpen((current) => !current)}
            aria-expanded={menuOpen}
            aria-controls={menuBarId}
            aria-label={menuOpen ? t('nav.closeMenu') : t('nav.openMenu')}
            className={clsx(
              'theme-accent-1-bg flex h-9 w-9 shrink-0 items-center justify-center rounded-full text-white opacity-60 transition-opacity hover:opacity-100',
              'focus-visible:opacity-100 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-500 focus-visible:ring-offset-2 dark:focus-visible:ring-offset-slate-900',
            )}
          >
            <Sparkles className="h-4 w-4" aria-hidden="true" />
          </button>
        </div>
      </header>

      <MenuBar id={menuBarId} open={menuOpen} onClose={() => setMenuOpen(false)} />

      <PageContainer className="flex-1 overflow-y-auto">
        <main id="main-content">
          <Outlet context={{ health, appName } satisfies AppShellContext} />
        </main>
      </PageContainer>
    </div>
  )
}
