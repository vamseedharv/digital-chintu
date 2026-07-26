import { useEffect } from 'react'
import type { ReactNode } from 'react'
import { useSettings } from '../api/useSettings'

// Drives the dashboard's color theme / glow intensity / motion energy —
// real, backend-persisted settings (see api/settings.ts's ColorTheme/
// GlowIntensity/MotionEnergy and SettingsPage.tsx's Appearance section) —
// by setting data-attributes on <html>, the same shape ThemeProvider
// already uses for its own `.dark` class toggle. index.css keys its
// `--theme-h1`/`--theme-h2`/`--glow-alpha`/`--border-alpha`/`--motion-scale`
// custom properties off these attributes; `:root` already defaults to
// Aurora Violet/Balanced/Dynamic, so there's nothing to gate rendering on
// while settings are still loading — no loading state to show here.
export function AppearanceProvider({ children }: { children: ReactNode }) {
  const { state } = useSettings()

  useEffect(() => {
    if (state.kind !== 'success') return

    const root = document.documentElement
    root.setAttribute('data-color-theme', state.data.color_theme)
    root.setAttribute('data-glow', state.data.glow_intensity)
    root.setAttribute('data-motion', state.data.motion_energy)
  }, [state])

  return <>{children}</>
}
