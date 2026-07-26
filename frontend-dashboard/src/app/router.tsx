import { createBrowserRouter } from 'react-router'
import type { RouteObject } from 'react-router'
import { AppShell } from './AppShell'
import { ConversationPage } from '../routes/ConversationPage'
import { DashboardPage } from '../routes/DashboardPage'
import { MediaPage } from '../routes/MediaPage'
import { OnboardingPage } from '../routes/OnboardingPage'
import { PhotoFramePage } from '../routes/PhotoFramePage'
import { SettingsPage } from '../routes/SettingsPage'
import { NotFoundPage } from '../routes/NotFoundPage'
import { ErrorPage } from '../routes/ErrorPage'

export const routes: RouteObject[] = [
  // Onboarding stays a sibling of AppShell, not a child: it's a one-time
  // wizard, not a navigable destination, and deliberately has no sidebar/
  // nav chrome — see AppShell.tsx for the redirect-gate that sends
  // incomplete-onboarding users there. /media and /photo-frame are now
  // full menu items (see navigation.ts) reached from either the Dashboard's
  // Now Playing tile/Photo Frame panel or the sidebar itself, so they're
  // children of AppShell like every other real page — losing the sidebar
  // when you navigate to a menu item would be a broken menu.
  { path: '/onboarding', element: <OnboardingPage />, errorElement: <ErrorPage /> },
  {
    path: '/',
    element: <AppShell />,
    errorElement: <ErrorPage />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'conversation', element: <ConversationPage /> },
      { path: 'media', element: <MediaPage /> },
      { path: 'photo-frame', element: <PhotoFramePage /> },
      { path: 'settings', element: <SettingsPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

export const router = createBrowserRouter(routes)
