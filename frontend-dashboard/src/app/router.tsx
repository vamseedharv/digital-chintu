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
  // Siblings of AppShell, not children of it: onboarding, the media
  // player, and the photo frame are each a focused, full-screen flow
  // without sidebar/nav chrome — see AppShell.tsx for the redirect-gate
  // that sends incomplete-onboarding users to /onboarding. /media and
  // /photo-frame are reached on demand from the Dashboard's Now Playing
  // tile / Photo Frame panel (see NowPlayingWidget.tsx/PhotoFramePanel.tsx),
  // not from the main nav — matching the reference design's own
  // "launched on demand" framing for both.
  { path: '/onboarding', element: <OnboardingPage />, errorElement: <ErrorPage /> },
  { path: '/media', element: <MediaPage />, errorElement: <ErrorPage /> },
  { path: '/photo-frame', element: <PhotoFramePage />, errorElement: <ErrorPage /> },
  {
    path: '/',
    element: <AppShell />,
    errorElement: <ErrorPage />,
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'conversation', element: <ConversationPage /> },
      { path: 'settings', element: <SettingsPage /> },
      { path: '*', element: <NotFoundPage /> },
    ],
  },
]

export const router = createBrowserRouter(routes)
