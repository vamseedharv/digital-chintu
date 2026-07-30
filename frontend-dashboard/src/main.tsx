import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router'
import { MotionConfig } from 'framer-motion'
import './index.css'
import { router } from './app/router.tsx'
import { I18nProvider } from './i18n/I18nProvider.tsx'
import { MediaControllerProvider } from './media/MediaControllerProvider.tsx'
import { NotificationCenterProvider } from './notifications/NotificationCenterProvider.tsx'
import { ThemeProvider } from './theme/ThemeProvider.tsx'
import { AppearanceProvider } from './theme/AppearanceProvider.tsx'
import { UserAuthProvider } from './users/UserAuthProvider.tsx'

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    {/* reducedMotion="user" makes every Framer Motion animation in the app
        respect prefers-reduced-motion automatically, in one place. */}
    <MotionConfig reducedMotion="user">
      <ThemeProvider>
        {/* Inside ThemeProvider: resolves the Aria voice-surface's colors
            against the same light/dark choice, see AppearanceProvider.tsx. */}
        <AppearanceProvider>
          <I18nProvider>
            {/* 028_Media_Controller: both the Dashboard (YouTubeWidget +
                NowPlayingTile) and the standalone /media route need the
                same shared "what's playing on YouTube right now" state,
                so this has to wrap the router, not live inside either
                route's own tree. */}
            {/* 029_Notifications: the toast stack + notification bell both
                need the same shared history/unread-count/live-connection
                state regardless of which route is active, so this also
                has to wrap the router rather than live inside AppShell. */}
            {/* 037_User_Profiles: the active household profile (and the
                switcher UI that changes it) is meaningful on every
                AppShell-child page, not one route — see
                users/UserAuthProvider.tsx's own docstring. */}
            <UserAuthProvider>
              <NotificationCenterProvider>
                <MediaControllerProvider>
                  <RouterProvider router={router} />
                </MediaControllerProvider>
              </NotificationCenterProvider>
            </UserAuthProvider>
          </I18nProvider>
        </AppearanceProvider>
      </ThemeProvider>
    </MotionConfig>
  </StrictMode>,
)
