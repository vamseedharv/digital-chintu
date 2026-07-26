// Shared translation-key lookups for the appearance presets — used by both
// OnboardingPage's step 3 and SettingsPage's Appearance section, so the two
// forms can't drift into different labels for the same preset.
import type { TranslationKey } from '../i18n/translations'
import type { ColorTheme, GlowIntensity, MotionEnergy } from './appearance'

export const COLOR_THEME_LABEL_KEY: Record<ColorTheme, TranslationKey> = {
  'Aurora Violet': 'settings.colorTheme.auroraViolet',
  'Sunset Amber': 'settings.colorTheme.sunsetAmber',
  'Emerald Ocean': 'settings.colorTheme.emeraldOcean',
  'Rose Nebula': 'settings.colorTheme.roseNebula',
  'Cyber Lime': 'settings.colorTheme.cyberLime',
  'Midnight Sapphire': 'settings.colorTheme.midnightSapphire',
}

export const GLOW_INTENSITY_LABEL_KEY: Record<GlowIntensity, TranslationKey> = {
  Subtle: 'settings.glowIntensity.subtle',
  Balanced: 'settings.glowIntensity.balanced',
  Neon: 'settings.glowIntensity.neon',
}

export const MOTION_ENERGY_LABEL_KEY: Record<MotionEnergy, TranslationKey> = {
  Calm: 'settings.motionEnergy.calm',
  Dynamic: 'settings.motionEnergy.dynamic',
}
