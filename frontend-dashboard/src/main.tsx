import { StrictMode } from 'react'
import { createRoot } from 'react-dom/client'
import { RouterProvider } from 'react-router'
import { MotionConfig } from 'framer-motion'
import './index.css'
import { router } from './app/router.tsx'
import { I18nProvider } from './i18n/I18nProvider.tsx'
import { ThemeProvider } from './theme/ThemeProvider.tsx'
import { AppearanceProvider } from './theme/AppearanceProvider.tsx'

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
            <RouterProvider router={router} />
          </I18nProvider>
        </AppearanceProvider>
      </ThemeProvider>
    </MotionConfig>
  </StrictMode>,
)
