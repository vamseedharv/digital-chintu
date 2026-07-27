import { useEffect } from 'react'
import { Outlet, useNavigate } from 'react-router'
import { useHealth } from '../api/useHealth'
import type { HealthState } from '../api/useHealth'
import { useSettings } from '../api/useSettings'
import { ToastStack } from '../components/notifications/ToastStack'
import { useTranslation } from '../i18n/useTranslation'

const DEFAULT_APP_NAME = 'Digital Chintu'

export interface AppShellContext {
  health: HealthState
  appName: string
}

// This app renders as a full-screen kiosk surface (TV app, phone, tablet,
// laptop secondary-display) matching the source Aria design 1:1 — no
// sidebar, no top bar. AppShell is now just: the onboarding redirect gate,
// health/appName resolution shared via Outlet context, and a skip-link for
// keyboard users (invisible until focused, so it doesn't add visible
// chrome). Each route owns its own full-viewport surface (see
// components/voice/VoiceSurface.tsx) instead of a shared PageContainer.
export function AppShell() {
  const { t } = useTranslation()
  const health = useHealth()
  const { state: settingsState } = useSettings()
  const appName = health.kind === 'success' ? health.data.app_name : DEFAULT_APP_NAME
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

  return (
    <>
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:absolute focus:left-4 focus:top-4 focus:z-50 focus:rounded-lg focus:bg-white focus:px-4 focus:py-2 focus:text-sm focus:font-medium focus:shadow-lg dark:focus:bg-slate-800"
      >
        {t('appShell.skipToContent')}
      </a>
      <main id="main-content" className="h-dvh w-dvw overflow-hidden">
        <Outlet context={{ health, appName } satisfies AppShellContext} />
      </main>
      {/* App-wide toast overlay (029_Notifications) — independent of
          whichever AppShell-child route is active, see ToastStack.tsx's
          own docstring. Not shown on /onboarding, /media, /photo-frame —
          those are siblings of AppShell, not children (see router.tsx). */}
      <ToastStack />
    </>
  )
}
