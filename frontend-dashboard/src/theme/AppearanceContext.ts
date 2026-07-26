import { createContext } from 'react'
import type { ColorTheme, GlowIntensity, MotionEnergy } from './appearance'

export interface AppearanceContextValue {
  colorTheme: ColorTheme
  glowIntensity: GlowIntensity
  motionEnergy: MotionEnergy
  setColorTheme: (value: ColorTheme) => void
  setGlowIntensity: (value: GlowIntensity) => void
  setMotionEnergy: (value: MotionEnergy) => void
}

export const AppearanceContext = createContext<AppearanceContextValue | undefined>(undefined)
