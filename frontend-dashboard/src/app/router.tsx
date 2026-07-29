import { createBrowserRouter } from 'react-router'
import type { RouteObject } from 'react-router'
import { AppShell } from './AppShell'
import { AdminAuthProvider } from '../admin/AdminAuthProvider'
import { AdminPage } from '../routes/AdminPage'
import { ConversationPage } from '../routes/ConversationPage'
import { DashboardPage } from '../routes/DashboardPage'
import { FileManagerPage } from '../routes/FileManagerPage'
import { MediaPage } from '../routes/MediaPage'
import { OnboardingPage } from '../routes/OnboardingPage'
import { PhotoFramePage } from '../routes/PhotoFramePage'
import { SettingsPage } from '../routes/SettingsPage'
import { NotFoundPage } from '../routes/NotFoundPage'
import { ErrorPage } from '../routes/ErrorPage'

export const routes: RouteObject[] = [
  // Siblings of AppShell, not children of it: each is a focused, full-bleed
  // flow without sidebar/nav chrome. Onboarding has AppShell's own
  // redirect-gate (see AppShell.tsx); Media/Photo Frame/File Manager are
  // launched from dashboard tiles (NowPlayingTile/PhotoFramePanel/
  // FilesWidget) and voice, and return via their own on-screen close
  // control, not any persistent chrome (this app has none — see
  // AppShell.tsx's own docstring). /admin has no dashboard tile at all;
  // its sole entry point is a deliberately unobtrusive link in
  // components/voice/FallbackNav.tsx's already-hidden-by-default manual
  // nav list (048_Admin_Panel is an operator surface, not a household-
  // facing feature). AdminAuthProvider is scoped to just this one route,
  // not mounted at the app root like NotificationCenterProvider.
  { path: '/onboarding', element: <OnboardingPage />, errorElement: <ErrorPage /> },
  { path: '/media', element: <MediaPage />, errorElement: <ErrorPage /> },
  { path: '/photo-frame', element: <PhotoFramePage />, errorElement: <ErrorPage /> },
  { path: '/files', element: <FileManagerPage />, errorElement: <ErrorPage /> },
  {
    path: '/admin',
    element: (
      <AdminAuthProvider>
        <AdminPage />
      </AdminAuthProvider>
    ),
    errorElement: <ErrorPage />,
  },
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
