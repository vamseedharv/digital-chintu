import { useCallback, useEffect, useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import { AppearanceContext } from './AppearanceContext'
import {
  computeAriaSurfaceVars,
  GLOW_INTENSITIES,
  MOTION_ENERGIES,
  COLOR_THEMES,
} from './appearance'
import type { ColorTheme, GlowIntensity, MotionEnergy } from './appearance'
import { useTheme } from './useTheme'

const STORAGE_KEY = 'chintu-appearance'

interface StoredAppearance {
  colorTheme: ColorTheme
  glowIntensity: GlowIntensity
  motionEnergy: MotionEnergy
}

const DEFAULTS: StoredAppearance = {
  colorTheme: 'Aurora Violet',
  glowIntensity: 'Balanced',
  motionEnergy: 'Dynamic',
}

function getInitialAppearance(): StoredAppearance {
  if (typeof window === 'undefined') return DEFAULTS

  try {
    const stored = window.localStorage.getItem(STORAGE_KEY)
    if (!stored) return DEFAULTS
    const parsed = JSON.parse(stored) as Partial<StoredAppearance>
    return {
      colorTheme: COLOR_THEMES.includes(parsed.colorTheme as ColorTheme)
        ? (parsed.colorTheme as ColorTheme)
        : DEFAULTS.colorTheme,
      glowIntensity: GLOW_INTENSITIES.includes(parsed.glowIntensity as GlowIntensity)
        ? (parsed.glowIntensity as GlowIntensity)
        : DEFAULTS.glowIntensity,
      motionEnergy: MOTION_ENERGIES.includes(parsed.motionEnergy as MotionEnergy)
        ? (parsed.motionEnergy as MotionEnergy)
        : DEFAULTS.motionEnergy,
    }
  } catch {
    return DEFAULTS
  }
}

// Local-only, like ThemeProvider's own dark/light choice (see
// theme/ThemeProvider.tsx) — these are cosmetic preferences for this
// browser/device's display, not account-wide data, so they don't need the
// backend Settings round-trip that wake_word/stt/tts toggles use. Renders
// the resolved --aria-* custom properties onto <html> so any voice/*
// component can read them via CSS without prop-drilling.
export function AppearanceProvider({ children }: { children: ReactNode }) {
  const { theme } = useTheme()
  const [appearance, setAppearance] = useState<StoredAppearance>(getInitialAppearance)

  useEffect(() => {
    window.localStorage.setItem(STORAGE_KEY, JSON.stringify(appearance))
  }, [appearance])

  useEffect(() => {
    const vars = computeAriaSurfaceVars(
      appearance.colorTheme,
      appearance.glowIntensity,
      appearance.motionEnergy,
      theme === 'dark',
    )
    const root = document.documentElement
    for (const [key, value] of Object.entries(vars)) {
      root.style.setProperty(key, value)
    }
  }, [appearance, theme])

  const setColorTheme = useCallback((value: ColorTheme) => {
    setAppearance((current) => ({ ...current, colorTheme: value }))
  }, [])
  const setGlowIntensity = useCallback((value: GlowIntensity) => {
    setAppearance((current) => ({ ...current, glowIntensity: value }))
  }, [])
  const setMotionEnergy = useCallback((value: MotionEnergy) => {
    setAppearance((current) => ({ ...current, motionEnergy: value }))
  }, [])

  const value = useMemo(
    () => ({
      colorTheme: appearance.colorTheme,
      glowIntensity: appearance.glowIntensity,
      motionEnergy: appearance.motionEnergy,
      setColorTheme,
      setGlowIntensity,
      setMotionEnergy,
    }),
    [appearance, setColorTheme, setGlowIntensity, setMotionEnergy],
  )

  return <AppearanceContext.Provider value={value}>{children}</AppearanceContext.Provider>
}
